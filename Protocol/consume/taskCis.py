import urllib2
from xml.etree import ElementTree as ET

from Utils.classTask import Task
from Utils.logSupport import log
from Utils import ibisXml

SERVICE_TYPE = "_ibisip_http._tcp.local."


class CisConsumerTask(Task):

    @staticmethod
    def _iter_local(element, localname):
        return [child for child in element.iter() if child.tag.split("}")[-1] == localname]

    @staticmethod
    def _destination_name(stop_point):
        destination = ibisXml.find(stop_point, "Destination")
        if destination is None:
            return None
        return ibisXml.scalar(destination, "DestinationName")

    @staticmethod
    def _current_stop(all_data, current_index):
        for stop_point in CisConsumerTask._iter_local(all_data, "StopPoint"):
            if ibisXml.scalar(stop_point, "StopIndex") == current_index:
                return {
                    "stop_ref": ibisXml.scalar(stop_point, "StopRef"),
                    "destination": CisConsumerTask._destination_name(stop_point),
                }
        return {}

    @staticmethod
    def parse(data):
        root = ET.fromstring(data)
        all_data = ibisXml.find(root, "AllData")
        if all_data is None:
            return {}
        current_index = ibisXml.scalar(all_data, "CurrentStopIndex")
        stop = CisConsumerTask._current_stop(all_data, current_index)
        trip = ibisXml.find(all_data, "TripInformation")
        return {
            "vehicle_id": ibisXml.scalar(all_data, "VehicleRef"),
            "service_journey_id": ibisXml.scalar(trip, "TripRef"),
            "stop_ref": stop.get("stop_ref"),
            "destination": stop.get("destination"),
        }

    def __init__(self, poll_seconds=5):
        Task.__init__(self, name="CisConsumer", time_sleep=poll_seconds)
        self._zeroconf = None
        self._url = None
        self._context = {}

    def context(self):
        return self._context

    def execute(self):
        if self._zeroconf is None:
            self._start_browser()
        if self._url is not None:
            self._poll()

    def _start_browser(self):
        from zeroconf import Zeroconf, ServiceBrowser
        self._zeroconf = Zeroconf()
        ServiceBrowser(self._zeroconf, SERVICE_TYPE, handlers=[self._on_change])
        log.info("{} --> browsing for CustomerInformationService".format(self.__class__.__name__))

    def _on_change(self, zeroconf, service_type, name, state_change):
        from zeroconf import ServiceStateChange
        if state_change is not ServiceStateChange.Added or "CustomerInformationService" not in name:
            return
        info = zeroconf.get_service_info(service_type, name)
        if info is None:
            return
        address = ".".join(str(ord(octet)) for octet in info.address)
        self._url = "http://{}:{}/CustomerInformationService/GetAllData".format(address, info.port)
        log.info("{} --> found at {}".format(self.__class__.__name__, self._url))
        self._poll()

    def _poll(self):
        try:
            response = urllib2.urlopen(self._url, timeout=10)
            data = response.read()
            response.close()
            parsed = self.parse(data)
            if parsed != self._context:
                log.info("{} --> {}".format(self.__class__.__name__, parsed))
            self._context = parsed
        except Exception as error:
            log.error("{} --> poll failed: {}".format(self.__class__.__name__, error))
