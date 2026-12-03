import socket as sck
import time
from copy import deepcopy
from threading import Lock

from Utils.logSupport import log


class Counts(object):

    _types = ['Global In', 'Global Out', 'Adult In', 'Kid In', 'WheelChair In', 'BabyBuggy In', 'Bicycle In', #NOSONAR
              'Unknown In', 'Adult Out', 'Kid Out', 'WheelChair Out', 'BabyBuggy Out', 'Bicycle Out', 'Unknown Out'] #NOSONAR

    def __init__(self):
        self._counts = dict(zip(self._types, [0] * len(self._types)))

    def fill_counts(self, data):
        self._counts = deepcopy(data)

    def dump_counts(self):
        return deepcopy(self._counts)

    def reset_counts(self):
        log.info("{} --> Reset Counts".format(self.__class__.__name__))
        self._counts = dict(zip(self._types, [0] * len(self._types)))


class CoreHandler(object):
    def __init__(self):
        self._core_srv_url = '127.0.0.1'
        self._core_srv_port = 90
        self._comm_size = 8192
        self._core_info = None
        self._socket_timeout_secs = 1.5
        self._comm_retries = 3

        self._data_length_sz = 5
        self._commands = {'Get-Version': 'get command=00001V0000',
                          'Get-Door-State': 'get command=00012READ_DRSTATE0000',
                          'Start-Count': 'get command=00001C0000',
                          'Stop-Count': 'get command=00001E0000',
                          'Get-Counts-Extended': 'get command=00002JN0000',
                          'Reset-Counts': 'get command=00001I0000',
                          'Write-DateTime': 'get command={}R{}0000',
                          'Set-Door-Mode-Manual': 'get command=00012DRMODEManual0000',
                          }

        self._lock = Lock()
        with self._lock:
            self._core_state = self._query_core_state()
            if self._core_state == 'Stopped':
                raise OSError ("Core is down!")
        self._config_core()

    def _config_core(self):
        self._read_device_info()
        self._set_manual_mode()

    def _read_device_info(self):
        success, res = self._send_command(self._commands['Get-Version'])
        if success:
            data = res.split('$')
            info = ({})
            info['Version'] = {'SOFTWARE': data[2],
                               'FIRMWARE': data[3],
                               'ALGORITHM': data[4]
            }
            info['Snr'] = data[5]
            self._core_info = info

    def _set_manual_mode(self):
        self._send_command(self._commands['Set-Door-Mode-Manual'])
        time.sleep(2)

    def _send_command(self, cmd):
        _max_retries = self._comm_retries
        res = None
        success = False
        for _ in range(_max_retries):
            res = self._send_tcp_command(cmd)
            success = False
            if res is not None:
                res = self._get_payload(res)
                success = True
                break

        return success, res

    def _send_tcp_command(self, cmd):
        try:
            _socket = sck.socket(sck.AF_INET, sck.SOCK_STREAM)
            _socket.settimeout(self._socket_timeout_secs)
            _socket.connect((self._core_srv_url, self._core_srv_port))
        except Exception as e:
            log.deep_debug("{} --> Error while sending TCP command: {}".format(self.__class__.__name__, e))
            return None
        else:
            try:
                msg = cmd + chr(10) + chr(00)
                _socket.sendall(msg)
                reception_data = _socket.recv(self._comm_size)
                _socket.close()
                return reception_data
            except Exception as e: # pragma: no cover
                log.deep_debug("{} --> Error while sending TCP command: {}".format(self.__class__.__name__, e)) # pragma: no cover
                return None # pragma: no cover

    def _get_payload(self, din):
        return din[self._data_length_sz:self._data_length_sz + int(din[0:self._data_length_sz])]

    def _get_core_state(self):
        self._update_core_status()
        return self._core_state

    def _update_core_status(self):
        log.deep_debug ('Core status updater running ...')
        with self._lock:
            self._core_state = self._query_core_state()

    def _query_core_state(self):
        success, _ = self._send_command(self._commands['Get-Door-State'])
        return 'Running' if success else 'Stopped'

    def core_is_stopped(self):
        return self._get_core_state() == 'Stopped'

    def get_version(self):
        return self._core_info['Version']

    def get_serial_number(self):
        return self._core_info['Snr']

    def start_count(self):
        success, res = self._send_command(self._commands['Get-Door-State'])
        if success:
            if 'Closed' in res:
                success, res = self._send_command(self._commands['Start-Count'])
            else:
                success = False
        return success

    def stop_count(self):
        success, res = self._send_command(self._commands['Get-Door-State'])
        if success:
            if 'Opened' in res:
                success, res = self._send_command(self._commands['Stop-Count'])
            else:
                success = False
        return success

    def reset_counts(self):
        success, _ = self._send_command(self._commands['Reset-Counts'])
        return success

    def start_counting(self):
        self.reset_counts()
        started = self.start_count()
        if started:
            log.info("{} --> counters reset; counting started".format(self.__class__.__name__))
        return started

    def counts_dict(self):
        try:
            return self.parse_counts(self.read_counts()).dump_counts()
        except Exception as error:
            log.warning("{} --> counts unavailable: {}".format(self.__class__.__name__, error))
            return {}

    def read_counts(self):
        _, res = self._send_command(self._commands['Get-Counts-Extended'])
        return res

    def read_door_state(self):
        _, res = self._send_command(self._commands['Get-Door-State'])
        return res

    @staticmethod
    def parse_counts(counts):
        counts_obj = Counts()
        counts_obj.fill_counts({
                'Global In': int(counts[0:10]),
                'Global Out': int(counts[10:20]),
                'Adult In': int(counts[20:24]),
                'Kid In': int(counts[24:28]),
                'WheelChair In': int(counts[28:32]),
                'BabyBuggy In': int(counts[32:36]),
                'Bicycle In': int(counts[36:40]),
                'Unknown In': int(counts[40:44]),
                'Adult Out': int(counts[44:48]),
                'Kid Out': int(counts[48:52]),
                'WheelChair Out': int(counts[52:56]),
                'BabyBuggy Out': int(counts[56:60]),
                'Bicycle Out': int(counts[60:64]),
                'Unknown Out': int(counts[64:68])
            })
        return counts_obj

    def write_date_time(self, date_time):
        cmd = self._commands['Write-DateTime'].format(str(1 + len(date_time)).zfill(5), date_time)
        success, res = self._send_command(cmd)
        if res == "E":
            raise OSError("Core clock synchronization fails")
        return success
