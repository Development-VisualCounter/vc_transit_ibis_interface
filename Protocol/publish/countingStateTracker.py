from xml.etree import ElementTree as ET
from threading import Lock

from Utils import ibisXml
from Utils.logSupport import log

SERVICE = "PassengerCountingService"

STOPPED = "Stopped"
START_REQUESTED = "StartRequested"
STARTED = "Started"
STOP_REQUESTED = "StopRequested"


class CountingStateTracker(object):

    def __init__(self, door_id):
        self._door_id = door_id
        self._state = STOPPED
        self._lock = Lock()

    def get_state(self):
        with self._lock:
            return self._state

    def on_start_requested(self):
        with self._lock:
            self._state = START_REQUESTED
            log.info("CountingStateTracker --> door {} state={}".format(self._door_id, self._state))

    def on_started(self):
        with self._lock:
            self._state = STARTED
            log.info("CountingStateTracker --> door {} state={}".format(self._door_id, self._state))

    def on_stop_requested(self):
        with self._lock:
            self._state = STOP_REQUESTED
            log.info("CountingStateTracker --> door {} state={}".format(self._door_id, self._state))

    def on_stopped(self):
        with self._lock:
            self._state = STOPPED
            log.info("CountingStateTracker --> door {} state={}".format(self._door_id, self._state))

    def request_start(self, success):
        self.on_start_requested()
        if success:
            self.on_started()
        else:
            self.on_stopped()
        return self._state

    def request_stop(self, success):
        self.on_stop_requested()
        if success:
            self.on_stopped()
        else:
            self.on_started()
        return self._state

    def build_counting_state_response(self, timestamp):
        root = ibisXml.response_root(SERVICE + ".GetCountingStateResponse")
        data = ET.SubElement(root, "Data")
        data.append(ibisXml.value_element("TimeStamp", timestamp))
        data.append(self._counting_state_element())
        return ibisXml.to_bytes(root)

    def build_counting_state_notification(self, timestamp):
        root = ibisXml.response_root(SERVICE + ".CountingStateNotification")
        data = ET.SubElement(root, "CountingStateNotificationData")
        data.append(ibisXml.value_element("TimeStamp", timestamp))
        data.append(self._counting_state_element())
        return ibisXml.to_bytes(root)

    def _counting_state_element(self):
        element = ET.Element("CountingStates")
        element.append(ibisXml.value_element("DoorID", self._door_id))
        element.append(ibisXml.text_element("CountingState", self.get_state()))
        return element
