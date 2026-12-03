import socket
import struct
import datetime
from datetime import timedelta

from Utils.classTask import Task
from Utils.logSupport import log
from Utils.clockSupport import set_date_time, local_offset_seconds

SERVICE_TYPE = "_ibisip_udp._udp.local."
DEFAULT_SNTP_PORT = 123
DEFAULT_POLL_SECONDS = 1024
# The SNTP Poll field is an exponent of two: 10 is 2**10 = 1024 s. RFC 4330 allows 4 (16 s) to 17 (about 36 h).
MIN_POLL = 4
MAX_POLL = 17
# The task wakes up every second, so a new interval counts from the sync that brought it.
TICK_SECONDS = 1
# VDV 301-2-10 (TimeService V1.0) names the TXT key "sntp-server"; "sntp-host" is kept for older announcers.
SNTP_ADDRESS_KEYS = ("sntp-server", "sntp-host")


def sntp_address_from(properties):
    for key in SNTP_ADDRESS_KEYS:
        value = (properties or {}).get(key)
        if value and value.strip():
            return value.strip()
    return None


def poll_exponent(seconds):
    """Poll field for an interval: the largest power of two that is not longer than it."""
    exponent = MIN_POLL
    while exponent < MAX_POLL and 2 ** (exponent + 1) <= seconds:
        exponent += 1
    return exponent


class TimeSyncTask(Task):

    NTP_EPOCH_OFFSET = 2208988800
    _REQUEST_FORMAT = "!B B b b 3I 4Q"
    _RESPONSE_FORMAT = "!B B b b I I 4s Q Q Q Q"

    @staticmethod
    def _ntp_to_datetime(ntp_timestamp):
        seconds = (ntp_timestamp >> 32) - TimeSyncTask.NTP_EPOCH_OFFSET
        return datetime.datetime.utcfromtimestamp(seconds)

    @staticmethod
    def request_packet(poll=MIN_POLL):
        li_vn_mode = (0 << 6) | (4 << 3) | 3
        return struct.pack(TimeSyncTask._REQUEST_FORMAT, li_vn_mode, 0, poll, -20, 0, 0, 0, 0, 0, 0, 0)

    @staticmethod
    def parse_stratum_and_poll(data):
        if len(data) < 48:
            raise ValueError("SNTP response too short")
        return struct.unpack(TimeSyncTask._RESPONSE_FORMAT, data[:48])[1:3]

    @staticmethod
    def parse_receive_timestamp(data):
        if len(data) < 48:
            raise ValueError("SNTP response too short")
        fields = struct.unpack(TimeSyncTask._RESPONSE_FORMAT, data[:48])
        return TimeSyncTask._ntp_to_datetime(fields[9])

    @staticmethod
    def to_core_datetime(moment):
        return moment.strftime("%H%M%S%d%m%Y")

    def __init__(self, core_handler, poll_seconds=DEFAULT_POLL_SECONDS, sntp_override=None):
        Task.__init__(self, name="TimeSync", time_sleep=TICK_SECONDS)
        self._core = core_handler
        self._configured_seconds = poll_seconds
        self._interval = poll_seconds
        self._seconds_left = 0
        # Servers copy this value into the reply (RFC 4330), so only a different one is the server's own.
        self._poll = poll_exponent(poll_seconds)
        self._zeroconf = None
        self._address = None
        self._port = DEFAULT_SNTP_PORT
        self._override = bool(sntp_override)
        if sntp_override:
            host, _, port = sntp_override.partition(":")
            self._address = host
            self._port = int(port) if port else DEFAULT_SNTP_PORT
            log.info("{} --> SNTP override set to {}:{}".format(self.__class__.__name__, self._address, self._port))

    def execute(self):
        if self._zeroconf is None and not self._override:
            self._start_browser()
        if self._address is None:
            return
        self._seconds_left -= TICK_SECONDS
        if self._seconds_left > 0:
            return
        self._sync()

    def _start_browser(self):
        from zeroconf import Zeroconf, ServiceBrowser
        self._zeroconf = Zeroconf()
        ServiceBrowser(self._zeroconf, SERVICE_TYPE, handlers=[self._on_change])
        log.info("{} --> browsing for TimeService ({})".format(self.__class__.__name__, SERVICE_TYPE))

    def _on_change(self, zeroconf, service_type, name, state_change):
        from zeroconf import ServiceStateChange
        if state_change is not ServiceStateChange.Added or "TimeService" not in name:
            return
        info = zeroconf.get_service_info(service_type, name)
        if info is None:
            return
        # This thread synchronises now, so execute() must not do it too when it sees the address.
        self._seconds_left = self._interval
        self._port = info.port
        self._address = (sntp_address_from(info.properties)
                         or ".".join(str(ord(octet)) for octet in info.address))
        log.info("{} --> found TimeService at {}:{}".format(self.__class__.__name__, self._address, self._port))
        self._sync()

    def _follow_server_poll(self, stratum, poll):
        """Use the interval of the server's Poll field when the server gives its own.

        RFC 4330 has the client ignore it, because the server only copies the request's value. Equal to the one
        sent, out of range, or in a refusal (stratum 0): the configured interval."""
        interval = self._configured_seconds
        if stratum != 0 and poll != self._poll and MIN_POLL <= poll <= MAX_POLL:
            interval = 2 ** poll
        if interval != self._interval:
            log.info("{} --> synchronising every {} s instead of {} s (POLL sent {}, received {})".format(
                self.__class__.__name__, interval, self._interval, self._poll, poll))
        self._interval = interval

    def _sync(self):
        self._synchronise()
        self._seconds_left = self._interval

    def _synchronise(self):
        try:
            udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            udp.settimeout(5)
            udp.sendto(self.request_packet(self._poll), (self._address, self._port))
            data, _ = udp.recvfrom(48)
            udp.close()
            utc_moment = self.parse_receive_timestamp(data)
            stratum, poll = self.parse_stratum_and_poll(data)
            local_moment = utc_moment + timedelta(seconds=local_offset_seconds())
            set_date_time(local_moment)
            self._core.write_date_time(self.to_core_datetime(local_moment))
            log.info("{} --> clock synced from {}:{} = {} (POLL sent {}, received {})".format(
                self.__class__.__name__, self._address, self._port, local_moment, self._poll, poll))
            self._follow_server_poll(stratum, poll)
        except Exception as error:
            log.error("{} --> sync failed: {}".format(self.__class__.__name__, error))
