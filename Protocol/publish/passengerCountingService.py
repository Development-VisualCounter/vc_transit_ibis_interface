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

OBJECT_CLASSES = ("Adult", "Child")


def counts_by_class(counts):
    # Every non-child passenger is reported as Adult: Global minus Kid.
    kid_in = counts.get("Kid In", 0)
    kid_out = counts.get("Kid Out", 0)
    return {
        "Adult": (counts.get("Global In", 0) - kid_in, counts.get("Global Out", 0) - kid_out),
        "Child": (kid_in, kid_out),
    }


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
                 counting_approach=APPROACH_PER_STOP_RESET):
        self._door_id = door_id
        self._core = core
        self._timestamp = timestamp_provider
        self._report = report
        self._subscription_manager = subscription_manager
        self._counting_state_tracker = counting_state_tracker
        self._approach = counting_approach
        self._lock = Lock()
        self._published_door_id = door_id
        self._published = dict((object_class, (0, 0)) for object_class in OBJECT_CLASSES)

    def register(self, dispatcher):
        base = "/" + SERVICE

        dispatcher.register("GET", base + "/GetAllData", self.get_all_data)
        dispatcher.register("POST", base + "/StartCounting", self.start_counting)
        dispatcher.register("POST", base + "/StopCounting", self.stop_counting)

        if self._counting_state_tracker is not None:
            dispatcher.register("GET", base + "/GetCountingState", self.get_counting_state)
            dispatcher.register("POST", base + "/GetCountingState", self.get_counting_state)

        if self._subscription_manager is not None:
            dispatcher.register("POST", base + "/SubscribeAllData", self.subscribe_all_data)
            dispatcher.register("POST", base + "/UnsubscribeAllData", self.unsubscribe_all_data)
            if self._counting_state_tracker is not None:
                dispatcher.register("POST", base + "/SubscribeCountingState", self.subscribe_counting_state)
                dispatcher.register("POST", base + "/UnsubscribeCountingState", self.unsubscribe_counting_state)

        if self._approach == APPROACH_PER_STOP_RESET:
            dispatcher.register("POST", base + "/RetrieveSpecificDoorData", self.retrieve_specific_door_data)
            dispatcher.register("POST", base + "/SetCounterData", self.set_counter_data)

        log.info("{} --> registered with {} approach (subscriptions {})".format(
            SERVICE, self._approach, "enabled" if self._subscription_manager is not None else "disabled"))

    def get_all_data(self, body=None):
        if self._approach == APPROACH_CUMULATIVE:
            door_id, by_class = self._door_id, counts_by_class(self._core.counts_dict())
        else:
            door_id, by_class = self._published_snapshot()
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
        by_class = counts_by_class(counts)
        log.info("{} --> RetrieveSpecificDoorData door={} counts={}".format(SERVICE, door_id, by_class))
        root = ibisXml.response_root(SERVICE + ".RetrieveSpecificDoorDataResponse")
        specific = ET.SubElement(root, "SpecificDoorData")
        specific.append(ibisXml.value_element("TimeStamp", self._timestamp()))
        specific.append(self._counting_data(door_id, by_class))
        if self._report is not None:
            self._report(counts)
        return ibisXml.to_bytes(root)

    def start_counting(self, body=None):
        accepted = self._core.start_counting()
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

    def _published_snapshot(self):
        with self._lock:
            return self._published_door_id, dict(self._published)

    def _apply_counter_data(self, request):
        with self._lock:
            door_id = request.get("door_id")
            if door_id:
                if door_id != self._door_id:
                    log.warning("{} --> SetCounterData DoorID {} differs from configured {}".format(
                        SERVICE, door_id, self._door_id))
                self._published_door_id = door_id
            for object_class, (entered, left) in request.get("counts", {}).items():
                if object_class not in self._published:
                    log.info("{} --> SetCounterData ignores ObjectClass {}".format(SERVICE, object_class))
                    continue
                old_in, old_out = self._published[object_class]
                self._published[object_class] = (
                    old_in if entered is None else entered,
                    old_out if left is None else left)
            log.info("{} --> SetCounterData published door={} counts={}".format(
                SERVICE, self._published_door_id, self._published))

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
        for object_class in OBJECT_CLASSES:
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
