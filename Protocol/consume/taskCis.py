import time
import urllib2
from xml.etree import ElementTree as ET

from Utils.classTask import Task
from Utils.logSupport import log
from Utils import ibisXml
from Protocol import vdvVersions
from Protocol.vdvVersions import DEFAULT_CIS_VERSION

SERVICE = "CustomerInformationService"
SERVICE_TYPE = "_ibisip_http._tcp.local."
# Where the CIS posts AllData notifications on our own IBIS HTTP server.
REPLY_PATH = "/CustomerInformationService/AllData"

MODE_SUBSCRIBE = "subscribe"
MODE_POLL = "poll"

DEFAULT_POLL_SECONDS = 5
DEFAULT_RESUBSCRIBE_SECONDS = 60

# (context key, VDV 301-2-3 element) read directly from AllData (table 3).
VEHICLE_STATE_FIELDS = [
    ("route_deviation", "RouteDeviation"),
    ("door_state", "DoorState"),
    ("in_panic", "InPanic"),
    ("vehicle_stop_requested", "VehicleStopRequested"),
    ("exit_side", "ExitSide"),
    ("moving_direction_forward", "MovingDirectionForward"),
    ("vehicle_mode", "VehicleMode"),
    ("speaker_active", "SpeakerActive"),
    ("stop_information_active", "StopInformationActive"),
    ("trip_state", "TripState"),
]

# What is logged, group by group, when an update from the CIS changes it. TimeStamp is kept in the
# context but never logged: it changes with every message.
LOG_GROUPS = [
    ("Stop", [("stop_index", "CurrentStopIndex"), ("stop_ref", "StopRef"), ("stop_name", "StopName"),
              ("stop_alternative_name", "StopAlternativeName"), ("platform", "Platform"),
              ("arrival_scheduled", "ArrivalScheduled"), ("arrival_expected", "ArrivalExpected"),
              ("departure_scheduled", "DepartureScheduled"), ("departure_expected", "DepartureExpected"),
              ("recorded_arrival_time", "RecordedArrivalTime"), ("distance_to_next_stop", "DistanceToNextStop"),
              ("fare_zones", "FareZone"), ("stop_announcement", "StopAnnouncement")]),
    ("Destination", [("display_content_ref", "DisplayContentRef"), ("destination_ref", "DestinationRef"),
                     ("destination", "DestinationName"), ("destination_short_name", "DestinationShortName"),
                     ("via_points", "ViaPoint"), ("additional_information", "AdditionalInformation"),
                     ("additional_information_n", "AdditionalInformation(n)"),
                     ("display_run_number", "RunNumber")]),
    ("Connections", [("connections", "Connection")]),
    ("Vehicle state", [("location_state", "LocationState")] + VEHICLE_STATE_FIELDS +
     [("my_own_vehicle_mode", "MyOwnVehicleMode")]),
    ("Vehicle", [("vehicle_id", "VehicleRef"), ("default_language", "DefaultLanguage")]),
    ("Trip", [("service_journey_id", "TripRef"), ("route_direction", "RouteDirection"),
              ("timetable_delay", "TimetableDelay"), ("additional_text_message", "AdditionalTextMessage"),
              ("additional_text_message_n", "AdditionalTextMessage(n)"),
              ("additional_announcement", "AdditionalAnnouncement"), ("run_number", "RunNumber"),
              ("pattern_number", "PatternNumber"), ("path_destination_number", "PathDestinationNumber"),
              ("next_trip_ref", "NextTripRef")]),
    ("Line", [("line_ref", "LineRef"), ("line_name", "LineName"), ("line_short_name", "LineShortName"),
              ("line_number", "LineNumber"), ("line_code", "LineCode")]),
    ("Global display", [("global_line_ref", "LineRef"), ("global_line_name", "LineName"),
                        ("global_destination", "DestinationName")]),
]

LINE_KEYS = ("line_ref", "line_name", "line_short_name", "line_number", "line_code")

# Fields that a CIS has only from a version on (VDV 301-2-1 version history, 4.4 and 4.5). With an older
# CIS version configured they are not read, even if the CIS sends them.
FIELDS_SINCE = [
    ("2.2", ("line_code", "trip_state", "my_own_vehicle_mode")),
    ("2.3", ("arrival_expected", "departure_expected", "additional_information_n", "display_run_number",
             "additional_text_message_n", "run_number", "pattern_number", "path_destination_number")),
]


class CisOperationError(Exception):
    """The CIS answered with OperationErrorMessage instead of the data."""


def _display(value):
    if value is None:
        return "-"
    if isinstance(value, str):
        return value
    try:
        return value.encode("utf-8")  # unicode on Python 2 (e.g. "Universita" with an accent)
    except AttributeError:
        return str(value)



class CisConsumerTask(Task):
    """Reads the journey context from the vehicle's CustomerInformationService (VDV 301-2-3).

    Subscribes to AllData and receives notifications on REPLY_PATH. While no subscription is
    active (the CIS refuses it, does not support it, or mode is "poll") it falls back to
    GetAllData every poll_seconds. The subscription is renewed every resubscribe_seconds, which
    also re-registers us when the CIS restarted and lost its subscribers.
    """

    @staticmethod
    def _joined(values, separator):
        values = [value for value in values if value]
        return separator.join(values) if values else None

    @staticmethod
    def _line(line, language):
        return {
            "line_ref": ibisXml.child_scalar(line, "LineRef"),
            "line_name": ibisXml.international_text(line, "LineName", language),
            "line_short_name": ibisXml.international_text(line, "LineShortName", language),
            "line_number": ibisXml.child_scalar(line, "LineNumber"),
            "line_code": ibisXml.child_scalar(line, "LineCode"),
        }

    @staticmethod
    def _via_point(via_point, language):
        return (ibisXml.international_text(via_point, "PlaceName", language)
                or ibisXml.international_text(via_point, "PlaceShortName", language)
                or ibisXml.child_scalar(via_point, "ViaPointRef"))

    @staticmethod
    def _display_content(display_content, language):
        """Line, destination, via points and additional information of one DisplayContentStructure."""
        destination = ibisXml.child(display_content, "Destination")
        content = {
            "display_content_ref": ibisXml.child_scalar(display_content, "DisplayContentRef"),
            "destination_ref": ibisXml.child_scalar(destination, "DestinationRef"),
            "destination": ibisXml.international_text(destination, "DestinationName", language),
            "destination_short_name": ibisXml.international_text(destination, "DestinationShortName", language),
            "via_points": CisConsumerTask._joined(
                [CisConsumerTask._via_point(via, language)
                 for via in ibisXml.children(display_content, "ViaPoint")], " / "),
            "additional_information": CisConsumerTask._joined(
                ibisXml.texts_in_language(display_content, "AdditionalInformation", language), " | "),
            "additional_information_n": CisConsumerTask._numbered(display_content, "AdditionalInformation", language),
            "display_run_number": ibisXml.child_scalar(display_content, "RunNumber"),
        }
        content.update(CisConsumerTask._line(ibisXml.child(display_content, "LineInformation"), language))
        return content

    @staticmethod
    def _numbered(element, prefix, language):
        """AdditionalInformation1..9 / AdditionalTextMessage1..9 (V2.3): "n: text" for each one sent."""
        texts = [(number, ibisXml.international_text(element, prefix + str(number), language))
                 for number in range(1, 10)]
        return CisConsumerTask._joined([str(number) + ": " + text for number, text in texts if text], " | ")

    @staticmethod
    def _display_content_of(element, localname, first_only=False):
        """The DisplayContent to use among several (VDV 301-2-1, 2.19): a device without a configured
        DisplayContentRef takes the first one whose DisplayContentRef is empty; otherwise the first one.
        first_only: CIS before 2.2, whose common structures did not define that rule yet: the first one."""
        contents = ibisXml.children(element, localname)
        for content in ([] if first_only else contents):
            if not (ibisXml.child_scalar(content, "DisplayContentRef") or "").strip():
                return content
        return contents[0] if contents else None

    @staticmethod
    def _announcement(announcement, language):
        return (ibisXml.international_text(announcement, "AnnouncementText", language)
                or ibisXml.international_text(announcement, "AnnouncementTTSText", language)
                or ibisXml.child_scalar(announcement, "AnnouncementRef"))

    @staticmethod
    def _connection(connection, language, netex=True):
        """One line per connection: '<type> <line> -> <destination> platform <p> at <time> (<state>)'."""
        display = CisConsumerTask._display_content(ibisXml.child(connection, "DisplayContent"), language)
        # ConnectionMode (NetexMode) exists from CIS 2.2; before, only TransportMode.
        mode = CisConsumerTask._netex_mode(ibisXml.child(connection, "ConnectionMode")) if netex else None
        if mode is None:
            transport = ibisXml.child(connection, "TransportMode")
            mode = (ibisXml.international_text(transport, "Name", language)
                    or ibisXml.child_scalar(transport, "VehicleTypeRef"))
        line = display["line_name"] or display["line_short_name"] or display["line_number"] or display["line_ref"]
        parts = [ibisXml.child_scalar(connection, "ConnectionType"), mode, line]
        if display["destination"]:
            parts.append("-> " + display["destination"])
        platform = ibisXml.child_scalar(connection, "Platform")
        if platform:
            parts.append("platform " + platform)
        departure = (ibisXml.child_scalar(connection, "ExpectedDepartureTime")
                     or ibisXml.child_scalar(connection, "ScheduledDepartureTime"))
        if departure:
            parts.append("at " + departure)
        state = ibisXml.child_scalar(connection, "ConnectionState")
        if state:
            parts.append("(" + state + ")")
        return " ".join(part for part in parts if part) or ibisXml.child_scalar(connection, "ConnectionRef")

    @staticmethod
    def _netex_mode(mode):
        """MyOwnVehicleMode / ConnectionMode (NetexMode): main mode, plus '/submode' when one is given."""
        if mode is None:
            return None
        # Children per the standard; the plain text of a CIS that writes the mode directly.
        values = [ibisXml.node_value(node) for node in mode] or [mode.text]
        values = [value.strip() for value in values if value and value.strip()]
        return "/".join(values) if values else None

    @staticmethod
    def _stop(stop_point, language, first_only=False):
        stop = {
            "stop_ref": ibisXml.child_scalar(stop_point, "StopRef"),
            "stop_name": ibisXml.international_text(stop_point, "StopName", language),
            "stop_alternative_name": ibisXml.international_text(stop_point, "StopAlternativeName", language),
            "platform": ibisXml.child_scalar(stop_point, "Platform"),
            "stop_announcement": CisConsumerTask._joined(
                [CisConsumerTask._announcement(item, language)
                 for item in ibisXml.children(stop_point, "StopAnnouncement")], " | "),
            "arrival_scheduled": ibisXml.child_scalar(stop_point, "ArrivalScheduled"),
            "arrival_expected": ibisXml.child_scalar(stop_point, "ArrivalExpected"),
            "departure_scheduled": ibisXml.child_scalar(stop_point, "DepartureScheduled"),
            "departure_expected": ibisXml.child_scalar(stop_point, "DepartureExpected"),
            "recorded_arrival_time": ibisXml.child_scalar(stop_point, "RecordedArrivalTime"),
            "distance_to_next_stop": ibisXml.child_scalar(stop_point, "DistanceToNextStop"),
            "connections": CisConsumerTask._joined(
                [CisConsumerTask._connection(item, language, netex=not first_only)
                 for item in ibisXml.children(stop_point, "Connection")], "; "),
            "fare_zones": CisConsumerTask._joined(
                [ibisXml.node_value(zone) for zone in ibisXml.children(stop_point, "FareZone")], ", "),
        }
        # The line and destination shown at the stop.
        stop.update(CisConsumerTask._display_content(
            CisConsumerTask._display_content_of(stop_point, "DisplayContent", first_only), language))
        return stop

    @staticmethod
    def _stop_points(trip):
        return ibisXml.children(ibisXml.child(trip, "StopSequence"), "StopPoint")

    @staticmethod
    def _current_stop(trip, current_index, language, first_only=False):
        """The StopPoint of the current trip whose StopIndex is CurrentStopIndex."""
        for stop_point in CisConsumerTask._stop_points(trip):
            if ibisXml.child_scalar(stop_point, "StopIndex") == current_index:
                return CisConsumerTask._stop(stop_point, language, first_only)
        return CisConsumerTask._stop(None, language)  # every stop field present, all None

    @staticmethod
    def _trip_line(trip, language, first_only=False):
        """The first line announced in the current trip, for a current stop without one."""
        for stop_point in CisConsumerTask._stop_points(trip):
            line = ibisXml.child(CisConsumerTask._display_content_of(stop_point, "DisplayContent", first_only),
                                 "LineInformation")
            if line is not None:
                return CisConsumerTask._line(line, language)
        return {}

    @staticmethod
    def operation_error(root):
        """OperationErrorMessage of a response, if the CIS sent one."""
        node = ibisXml.find(root, "OperationErrorMessage")
        if node is None:
            return None
        return ibisXml.node_value(node) or ""

    @staticmethod
    def parse(data, preferred_language=None, version=DEFAULT_CIS_VERSION):
        """preferred_language: texts in this language when the CIS sends it; otherwise its DefaultLanguage.
        version: CIS version configured; the fields it does not have yet are left empty (FIELDS_SINCE)."""
        root = ET.fromstring(data)
        all_data = ibisXml.find(root, "AllData")
        if all_data is None:
            error = CisConsumerTask.operation_error(root)
            if error is not None:
                raise CisOperationError("OperationErrorMessage: {}".format(_display(error)))
            return {}
        default_language = ibisXml.child_scalar(all_data, "DefaultLanguage")
        language = preferred_language or default_language
        trips = ibisXml.children(all_data, "TripInformation")
        # TripInformation 0:2: the current trip and, optionally, the next one.
        trip = trips[0] if trips else None
        next_trip = trips[1] if len(trips) > 1 else None
        current_index = ibisXml.child_scalar(all_data, "CurrentStopIndex")
        first_only = not vdvVersions.at_least(version, "2.2")
        stop = CisConsumerTask._current_stop(trip, current_index, language, first_only)
        parsed = {
            "timestamp": ibisXml.child_scalar(all_data, "TimeStamp"),
            "vehicle_id": ibisXml.child_scalar(all_data, "VehicleRef"),
            "default_language": default_language,
            "service_journey_id": ibisXml.child_scalar(trip, "TripRef"),
            "location_state": ibisXml.child_scalar(trip, "LocationState"),
            "timetable_delay": ibisXml.child_scalar(trip, "TimetableDelay"),
            "additional_text_message": CisConsumerTask._joined(
                ibisXml.texts_in_language(trip, "AdditionalTextMessage", language), " | "),
            "additional_text_message_n": CisConsumerTask._numbered(trip, "AdditionalTextMessage", language),
            "run_number": ibisXml.child_scalar(trip, "RunNumber"),
            "pattern_number": ibisXml.child_scalar(trip, "PatternNumber"),
            "path_destination_number": ibisXml.child_scalar(trip, "PathDestinationNumber"),
            "additional_announcement": CisConsumerTask._joined(
                [CisConsumerTask._announcement(item, language)
                 for item in ibisXml.children(trip, "AdditionalAnnouncement")], " | "),
            "route_direction": ibisXml.child_scalar(trip, "RouteDirection"),
            "next_trip_ref": ibisXml.child_scalar(next_trip, "TripRef"),
            "stop_index": current_index,
            "my_own_vehicle_mode": CisConsumerTask._netex_mode(ibisXml.child(all_data, "MyOwnVehicleMode")),
        }
        parsed.update(stop)
        # Line of the current stop; without one, the first line announced in the current trip.
        line = stop if stop.get("line_ref") else CisConsumerTask._trip_line(trip, language, first_only)
        for key in LINE_KEYS:
            parsed[key] = line.get(key)
        for key, element in VEHICLE_STATE_FIELDS:
            parsed[key] = ibisXml.child_scalar(all_data, element)
        # GlobalDisplayContent 0:*: what the displays show outside a trip.
        global_content = CisConsumerTask._display_content(
            CisConsumerTask._display_content_of(all_data, "GlobalDisplayContent", first_only), language)
        parsed["global_line_ref"] = global_content["line_ref"]
        parsed["global_line_name"] = global_content["line_name"]
        parsed["global_destination"] = global_content["destination"]
        for since, keys in FIELDS_SINCE:
            if not vdvVersions.at_least(version, since):
                for key in keys:
                    parsed[key] = None
        return parsed

    @staticmethod
    def changes(old, new):
        """One (group, "Element=current, ...") pair per group whose values differ."""
        lines = []
        for group, fields in LOG_GROUPS:
            # Only the fields that changed, each with its current value.
            changed = ["{}={}".format(element, _display(new.get(key))) for key, element in fields
                       if old.get(key) != new.get(key)]
            if changed:
                lines.append((group, ", ".join(changed)))
        return lines

    @staticmethod
    def subscribe_request(operation, client_ip, reply_port):
        root = ET.Element("{}.{}Request".format(SERVICE, operation))
        root.append(ibisXml.value_element("Client-IP-Address", client_ip))
        root.append(ibisXml.value_element("ReplyPort", reply_port))
        root.append(ibisXml.value_element("ReplyPath", REPLY_PATH))
        return ibisXml.to_bytes(root)

    @staticmethod
    def subscription_response(data):
        """(Active, Heartbeat, OperationErrorMessage) of a SubscribeAllData response; missing ones are None."""
        root = ET.fromstring(data)
        active = (ibisXml.scalar(root, "Active") or "").strip().lower() == "true"
        return active, ibisXml.scalar(root, "Heartbeat"), CisConsumerTask.operation_error(root)

    @staticmethod
    def subscription_active(data):
        return CisConsumerTask.subscription_response(data)[0]

    @staticmethod
    def notification_response(accepted):
        root = ibisXml.response_root("DataAcceptedResponse")
        data = ET.SubElement(root, "DataAcceptedResponseData")
        data.append(ibisXml.value_element("DataAccepted", "true" if accepted else "false"))
        return ibisXml.to_bytes(root)

    def __init__(self, reply_host=None, reply_port=None, mode=MODE_SUBSCRIBE,
                 poll_seconds=DEFAULT_POLL_SECONDS, resubscribe_seconds=DEFAULT_RESUBSCRIBE_SECONDS,
                 clock=time.time, language=None, version=DEFAULT_CIS_VERSION):
        Task.__init__(self, name="CisConsumer", time_sleep=poll_seconds)
        self._reply_host = reply_host
        self._reply_port = reply_port
        self._mode = mode if reply_host and reply_port else MODE_POLL
        self._poll_seconds = poll_seconds
        self._resubscribe_seconds = resubscribe_seconds
        self._clock = clock
        self._language = language or None
        self._version = version
        self._subscribe_warned = False
        self._zeroconf = None
        self._base_url = None
        self._subscribed = False
        self._last_subscribe = None
        self._poll_failing = False
        self._context = {}

    def context(self):
        return self._context

    def subscribed(self):
        return self._subscribed

    def register(self, dispatcher):
        dispatcher.register("POST", REPLY_PATH, self.on_notification, quiet=True)

    def execute(self):
        if self._zeroconf is None:
            self._start_browser()
        if self._base_url is None:
            return
        if self._mode == MODE_SUBSCRIBE and self._subscription_due():
            self._subscribe()
        if not self._subscribed:
            self._poll()

    def on_notification(self, body):
        try:
            self._update_context(self.parse(body, self._language, self._version), "notification")
            return self.notification_response(True)
        except Exception as error:
            log.error("{} --> invalid AllData notification: {}".format(self.__class__.__name__, error))
            return self.notification_response(False)

    def _subscription_due(self):
        if not self._subscribed or self._last_subscribe is None:
            return True
        return self._clock() - self._last_subscribe >= self._resubscribe_seconds

    def _start_browser(self):
        from zeroconf import Zeroconf, ServiceBrowser
        self._zeroconf = Zeroconf()
        ServiceBrowser(self._zeroconf, SERVICE_TYPE, handlers=[self._on_change])
        log.info("{} --> browsing for {} (mode={})".format(self.__class__.__name__, SERVICE, self._mode))

    def _on_change(self, zeroconf, service_type, name, state_change):
        from zeroconf import ServiceStateChange
        if SERVICE not in name:
            return
        if state_change is ServiceStateChange.Removed:
            self._forget(name)
            return
        if state_change is not ServiceStateChange.Added:
            return
        info = zeroconf.get_service_info(service_type, name)
        if info is None:
            return
        address = ".".join(str(ord(octet)) for octet in info.address)
        self._base_url = "http://{}:{}/{}".format(address, info.port, SERVICE)
        self._subscribed = False
        self._last_subscribe = None
        self._subscribe_warned = False
        self._poll_failing = False
        log.info("{} --> found at {}".format(self.__class__.__name__, self._base_url))
        self.execute()

    def _forget(self, name):
        if self._base_url is None:
            return
        log.warning("{} --> {} removed; journey context cleared".format(self.__class__.__name__, name))
        self._base_url = None
        self._subscribed = False
        self._last_subscribe = None
        self._context = {}

    def _subscribe(self):
        was_subscribed = self._subscribed
        self._last_subscribe = self._clock()
        reason = "Active=false"
        heartbeat = None
        try:
            body = self.subscribe_request("SubscribeAllData", self._reply_host, self._reply_port)
            active, heartbeat, error = self.subscription_response(
                self._post(self._base_url + "/SubscribeAllData", body))
            if not vdvVersions.at_least(self._version, "2.2"):
                heartbeat = None  # Heartbeat exists from CIS 2.2
            if error is not None:
                reason = "OperationErrorMessage: {}".format(_display(error))
        except Exception as error:
            active = False
            reason = error
        self._subscribed = active
        if active:
            self._subscribe_warned = False
            if not was_subscribed:
                log.info("{} --> subscribed to AllData (notifications to {}:{}{}{})".format(
                    self.__class__.__name__, self._reply_host, self._reply_port, REPLY_PATH,
                    ", heartbeat {}".format(heartbeat) if heartbeat else ""))
        elif not self._subscribe_warned:
            # Logged once until the subscription works again, so a CIS without it does not flood the log.
            self._subscribe_warned = True
            log.warning("{} --> AllData subscription not active ({}); using GetAllData every {} s".format(
                self.__class__.__name__, reason, self._poll_seconds))

    def _poll(self):
        try:
            response = urllib2.urlopen(self._base_url + "/GetAllData", timeout=10)
            data = response.read()
            response.close()
            self._update_context(self.parse(data, self._language, self._version), "GetAllData")
            if self._poll_failing:
                log.info("{} --> GetAllData working again".format(self.__class__.__name__))
            self._poll_failing = False
        except Exception as error:
            if not self._poll_failing:
                log.error("{} --> GetAllData failed: {} (further failures not logged)".format(
                    self.__class__.__name__, error))
            self._poll_failing = True

    def _update_context(self, parsed, source):
        for group, text in self.changes(self._context, parsed):
            log.info("{} --> {} ({}): {}".format(self.__class__.__name__, group, source, text))
        self._context = parsed

    @staticmethod
    def _post(url, body):
        request = urllib2.Request(url, body, {"Content-Type": "text/xml"})
        response = urllib2.urlopen(request, timeout=5)
        try:
            return response.read()
        finally:
            response.close()
