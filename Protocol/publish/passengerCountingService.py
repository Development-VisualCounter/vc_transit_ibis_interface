from threading import Lock
from xml.etree import ElementTree as ET

from Utils import ibisXml
from Utils.logSupport import log
from Protocol.publish.subscriptionManager import ALL_DATA, COUNTING_STATE

SERVICE = "PassengerCountingService"

APPROACH_CUMULATIVE = "cumulative"
APPROACH_PER_STOP_RESET = "per_stop_reset"

OBJECT_CLASS_MAP = [
    ("Adult", "Adult In", "Adult Out"),
    ("Child", "Kid In", "Kid Out"),
]

# VDV 301-2-8 ObjectClass -> class names in the core's JN answer whose counts it carries.
# Unknown may be a person: VDV rule 3 counts persons as Adult + Child only, so Unknown is added to Adult.
CORE_CLASS_MAP = [
    ("Adult", ("Adult", "Unknown")),
    ("Child", ("Kid",)),
    ("Bike", ("Bicycle",)),
    ("WheelChair", ("WheelChair",)),
    ("Pram", ("BabyBuggy",)),
]

OBJECT_CLASSES = tuple(object_class for object_class, _ in CORE_CLASS_MAP)

# The DoorCountingObjectClassEnumeration values (IBIS-IP Enumerations V1.0 and V2.2) the sensor can fill,
# in the order they are sent. Unidentified and Other are not offered.
VDV_OBJECT_CLASSES = OBJECT_CLASSES
DEFAULT_OBJECT_CLASSES = OBJECT_CLASSES


def class_map_from_config(object_classes):
    """vdv.object_classes of app_config.json, the ObjectClasses to send, as a class map; the default if empty.
    Names that are not offered are left out."""
    if not object_classes:
        return CORE_CLASS_MAP
    if isinstance(object_classes, dict):  # first form of the setting: {ObjectClass: [core classes]}
        object_classes = list(object_classes.keys())
    class_map = [(object_class, sources) for object_class, sources in CORE_CLASS_MAP if object_class in object_classes]
    return class_map or CORE_CLASS_MAP


def counts_by_class(counts, class_map=None):
    return dict(
        (object_class, (sum(counts.get(name + " In", 0) for name in core_classes),
                        sum(counts.get(name + " Out", 0) for name in core_classes)))
        for object_class, core_classes in (class_map or CORE_CLASS_MAP))


def _to_int(text):
    try:
        return int(text.strip())
    except (AttributeError, ValueError):
        return None


class PassengerCountingService(object):

    @staticmethod
    def open_state_of(core):
        door_state = core.read_door_state()
        if door_state is not None and "Opened" in door_state:
            return "SingleDoorOpen"
        return "SingleDoorClosed"

    @staticmethod
    def count_quality_of(core):
        return "Defect" if core.core_is_stopped() else "Regular"

    def __init__(self, door_id, core, timestamp_provider, report=None,
                 subscription_manager=None, counting_state_tracker=None,
                 counting_approach=APPROACH_PER_STOP_RESET, class_map=None, counting_state_operations=True):
        self._door_id = door_id
        self._class_map = class_map or CORE_CLASS_MAP
        # GetCountingState and its subscription exist from PassengerCountingService V2.1.
        self._counting_state_operations = counting_state_operations
        self._object_classes = tuple(object_class for object_class, _ in self._class_map)
        self._core = core
        self._timestamp = timestamp_provider
        self._report = report
        self._subscription_manager = subscription_manager
        self._counting_state_tracker = counting_state_tracker
        self._approach = counting_approach
        self._lock = Lock()
        self._published_door_id = door_id
        # per_stop_reset: what SetCounterData added to the sensor's counts of the stop, per ObjectClass,
        # so the counts read are the ones it set plus what was counted since. StartCounting clears it.
        self._offsets = {}

    def register(self, dispatcher):
        base = "/" + SERVICE

        dispatcher.register("GET", base + "/GetAllData", self.get_all_data)
        dispatcher.register("POST", base + "/StartCounting", self.start_counting)
        dispatcher.register("POST", base + "/StopCounting", self.stop_counting)

        counting_state = self._counting_state_tracker is not None and self._counting_state_operations
        if counting_state:
            dispatcher.register("GET", base + "/GetCountingState", self.get_counting_state)
            dispatcher.register("POST", base + "/GetCountingState", self.get_counting_state)

        if self._subscription_manager is not None:
            dispatcher.register("POST", base + "/SubscribeAllData", self.subscribe_all_data)
            dispatcher.register("POST", base + "/UnsubscribeAllData", self.unsubscribe_all_data)
            if counting_state:
                dispatcher.register("POST", base + "/SubscribeCountingState", self.subscribe_counting_state)
                dispatcher.register("POST", base + "/UnsubscribeCountingState", self.unsubscribe_counting_state)

        if self._approach == APPROACH_PER_STOP_RESET:
            dispatcher.register("POST", base + "/RetrieveSpecificDoorData", self.retrieve_specific_door_data)
            dispatcher.register("POST", base + "/SetCounterData", self.set_counter_data)

        log.info("{} --> registered with {} approach (subscriptions {}, CountingState operations {}), sending {}".format(
            SERVICE, self._approach, "enabled" if self._subscription_manager is not None else "disabled",
            "enabled" if counting_state else "disabled", ", ".join(self._object_classes)))

    def get_all_data(self, body=None):
        if self._approach == APPROACH_CUMULATIVE:
            door_id, by_class = self._door_id, counts_by_class(self._core.counts_dict(), self._class_map)
        else:
            door_id, by_class = self._published_door_id, self._stop_counts(self._core.counts_dict())
        log.info("{} --> GetAllData door={} counts={}".format(SERVICE, door_id, by_class))
        root = ibisXml.response_root(SERVICE + ".GetAllDataResponse")
        all_data = ET.SubElement(root, "AllData")
        all_data.append(ibisXml.value_element("TimeStamp", self._timestamp()))
        all_data.append(self._counting_data(door_id, by_class))
        return ibisXml.to_bytes(root)

    def retrieve_specific_door_data(self, body=None):
        door_id = self._requested_door_id(body) or self._door_id
        if door_id != self._door_id:
            log.warning("{} --> RetrieveSpecificDoorData DoorID {} differs from configured {}".format(
                SERVICE, door_id, self._door_id))
        counts = self._core.counts_dict()
        by_class = self._stop_counts(counts)
        log.info("{} --> RetrieveSpecificDoorData door={} counts={}".format(SERVICE, door_id, by_class))
        root = ibisXml.response_root(SERVICE + ".RetrieveSpecificDoorDataResponse")
        specific = ET.SubElement(root, "SpecificDoorData")
        specific.append(ibisXml.value_element("TimeStamp", self._timestamp()))
        specific.append(self._counting_data(door_id, by_class))
        if self._report is not None:
            self._report(counts)
        return ibisXml.to_bytes(root)

    def start_counting(self, body=None):
        # per_stop_reset: each stop starts from zero. cumulative: the counts keep growing, so nothing is reset.
        if self._approach == APPROACH_CUMULATIVE:
            accepted = self._core.start_count()
        else:
            accepted = self._core.start_counting()
            if accepted:
                with self._lock:
                    self._offsets = {}
        log.info("{} --> StartCounting accepted={}".format(SERVICE, accepted))
        if self._counting_state_tracker is not None:
            self._counting_state_tracker.request_start(accepted)
        return ibisXml.data_accepted_response(
            "StartCounting", self._timestamp(), accepted, "Counting core did not start counting")

    def stop_counting(self, body=None):
        accepted = self._core.stop_count()
        log.info("{} --> StopCounting accepted={}".format(SERVICE, accepted))
        if self._counting_state_tracker is not None:
            self._counting_state_tracker.request_stop(accepted)
        return ibisXml.data_accepted_response(
            "StopCounting", self._timestamp(), accepted, "Counting core did not stop counting")

    def set_counter_data(self, body=None):
        request = self._parse_set_counter_body(body)
        log.info("{} --> SetCounterData request={}".format(SERVICE, request))
        if request:
            self._apply_counter_data(request)
            if self._subscription_manager is not None and self._subscription_manager.has_subscribers(ALL_DATA):
                self._subscription_manager.notify_later(ALL_DATA, self.get_all_data)
        else:
            log.info("{} --> SetCounterData without counter values, published counts unchanged".format(SERVICE))
        return ibisXml.data_accepted_response("SetCounterData", self._timestamp(), True)

    def subscribe_all_data(self, body=None):
        return self._subscription_manager.handle_subscribe(SERVICE, ALL_DATA, body, self.get_all_data)

    def unsubscribe_all_data(self, body=None):
        return self._subscription_manager.handle_unsubscribe(SERVICE, ALL_DATA, body)

    def get_counting_state(self, body=None):
        log.info("{} --> GetCountingState state={}".format(SERVICE, self._counting_state_tracker.get_state()))
        return self._counting_state_tracker.build_counting_state_response(self._timestamp())

    def subscribe_counting_state(self, body=None):
        return self._subscription_manager.handle_subscribe(
            SERVICE, COUNTING_STATE, body, self._counting_state_notification)

    def unsubscribe_counting_state(self, body=None):
        return self._subscription_manager.handle_unsubscribe(SERVICE, COUNTING_STATE, body)

    def _counting_state_notification(self):
        return self._counting_state_tracker.build_counting_state_notification(self._timestamp())

    def _stop_counts(self, counts):
        """per_stop_reset: the sensor's counts since the last StartCounting, as changed by SetCounterData."""
        by_class = counts_by_class(counts, self._class_map)
        with self._lock:
            offsets = dict(self._offsets)
        return dict((object_class, (max(0, entered + offsets.get(object_class, (0, 0))[0]),
                                    max(0, left + offsets.get(object_class, (0, 0))[1])))
                    for object_class, (entered, left) in by_class.items())

    def _apply_counter_data(self, request):
        sensor = counts_by_class(self._core.counts_dict(), self._class_map)
        with self._lock:
            door_id = request.get("door_id")
            if door_id:
                if door_id != self._door_id:
                    log.warning("{} --> SetCounterData DoorID {} differs from configured {}".format(
                        SERVICE, door_id, self._door_id))
                self._published_door_id = door_id
            for object_class, (entered, left) in request.get("counts", {}).items():
                if object_class not in sensor:
                    log.info("{} --> SetCounterData ignores ObjectClass {}".format(SERVICE, object_class))
                    continue
                sensor_in, sensor_out = sensor[object_class]
                old_in, old_out = self._offsets.get(object_class, (0, 0))
                # From now on this ObjectClass reads as the value set plus what is counted after it.
                self._offsets[object_class] = (
                    old_in if entered is None else entered - sensor_in,
                    old_out if left is None else left - sensor_out)
            log.info("{} --> SetCounterData door={} counts set={}".format(
                SERVICE, self._published_door_id, request.get("counts", {})))

    @staticmethod
    def _requested_door_id(body):
        if not body:
            return None
        try:
            ids = ibisXml.door_ids(ibisXml.parse_request(body))
        except Exception as error:
            log.warning("{} --> RetrieveSpecificDoorData body parse error: {}".format(SERVICE, error))
            return None
        return ids[0].strip() if ids and ids[0] else None

    @staticmethod
    def _parse_set_counter_body(body):
        if not body:
            return {}
        try:
            root = ibisXml.parse_request(body)
        except Exception as error:
            log.warning("{} --> SetCounterData body parse error: {}".format(SERVICE, error))
            return {}
        door_ids = ibisXml.door_ids(root)
        counts = {}
        for element in root.iter():
            if element.tag.split("}")[-1] != "CountSet":
                continue
            object_class = None
            entered = None
            left = None
            for child in element:
                name = child.tag.split("}")[-1]
                if name == "ObjectClass":
                    object_class = (ibisXml.first_value(child) or "").strip()
                elif name == "In":
                    entered = _to_int(ibisXml.first_value(child))
                elif name == "Out":
                    left = _to_int(ibisXml.first_value(child))
            if object_class:
                counts[object_class] = (entered, left)
        door_id = door_ids[0].strip() if door_ids and door_ids[0] else None
        if door_id is None and not counts:
            return {}
        return {"door_id": door_id, "counts": counts}

    def _counting_data(self, door_id, by_class):
        element = ET.Element("CountingData")
        element.append(ibisXml.value_element("DoorID", door_id))
        quality = self.count_quality_of(self._core)
        for object_class in self._object_classes:
            entered, left = by_class.get(object_class, (0, 0))
            count = ET.SubElement(element, "Count")
            count.append(ibisXml.text_element("ObjectClass", object_class))
            count.append(ibisXml.value_element("In", entered))
            count.append(ibisXml.value_element("Out", left))
            count.append(ibisXml.text_element("CountQuality", quality))
        state = ET.SubElement(element, "State")
        state.append(ibisXml.value_element("OpenState", self.open_state_of(self._core)))
        state.append(ibisXml.value_element("OperationState", "Normal"))
        return element
