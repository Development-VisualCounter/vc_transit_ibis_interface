from xml.etree import ElementTree as ET

from Utils.classTask import Task
from Utils.clockSupport import get_date_time, local_offset_seconds
from Utils import ibisXml
from Config.config import appConfig
from Protocol.publish.ibisHttpServer import Dispatcher, IbisHttpServer
from Protocol.publish.deviceManagementService import DeviceManagementService
from Protocol.publish.passengerCountingService import (
    PassengerCountingService, OBJECT_CLASS_MAP, APPROACH_PER_STOP_RESET, class_map_from_config)
from Protocol.publish.subscriptionManager import SubscriptionManager
from Protocol.publish.countingStateTracker import CountingStateTracker
from Protocol.publish.notificationTask import NotificationTask
from Protocol.report.ftpSender import SftpSender
from Protocol import vdvVersions

IBIS_SERVICES = [vdvVersions.PCS, vdvVersions.DMS]


def service_versions(app_config):
    """(service, IBIS-IP-Version) of every service offered, for ServiceInformation and the announcement."""
    return [(vdvVersions.PCS, vdvVersions.pcs_version(app_config)),
            (vdvVersions.DMS, vdvVersions.dms_version(app_config))]


class IbisServerTask(Task):

    BGS_ROOT = "PassengerCountingServiceBGS_457-3.GetAllDataResponse"
    BGS_XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
    BGS_SCHEMA_LOCATION = "IBIS-IP_PassengerCountingServiceBGS_457-3_V1.0.xsd"

    @staticmethod
    def to_journey(context):
        return {
            "service_journey_id": context.get("service_journey_id") or "",
            "vehicle_id": context.get("vehicle_id") or "",
            "destination": context.get("destination") or "",
            "departure_time": "",
            "destination_time": "",
        }

    @staticmethod
    def to_stop(context, timestamp):
        return {
            "stop_ref": context.get("stop_ref") or "",
            "timestamp_start": timestamp,
            "timestamp_end": timestamp,
        }

    @staticmethod
    def _append_header_journey(parent, journey):
        header = ET.SubElement(parent, "HeaderServiceJourney")
        header.append(ibisXml.text_element("ServiceJourneyID", journey.get("service_journey_id", "")))
        header.append(ibisXml.text_element("DataType", "RawData"))
        header.append(ibisXml.text_element("ServiceJourneyDepartureTime", journey.get("departure_time", "")))
        header.append(ibisXml.text_element("ServiceJourneyDestinationTime", journey.get("destination_time", "")))
        header.append(ibisXml.text_element("Destination", journey.get("destination", "")))

    @staticmethod
    def _append_header_data(parent, journey):
        header = ET.SubElement(parent, "HeaderData")
        header.append(ibisXml.text_element("TypeOfSurvey", "automatic"))
        header.append(ibisXml.value_element("AllVehiclesOfThisJourney", "true"))
        header.append(ibisXml.value_element("AllCountingAreas", "true"))
        header.append(ibisXml.text_element("VehicleID", journey.get("vehicle_id", "")))

    @staticmethod
    def _append_stop_information(parent, stop):
        info = ET.SubElement(parent, "StopInformation")
        info.append(ibisXml.text_element("StopStatus", "normal"))
        info.append(ibisXml.value_element("StopRef", stop.get("stop_ref", "")))

    @staticmethod
    def _append_header_counting(parent, stop, sequential_number):
        header = ET.SubElement(parent, "HeaderCounting")
        header.set("QueryType", "at stop")
        header.append(ibisXml.text_element("SequentialNumber", sequential_number))
        header.append(ibisXml.value_element("TimeStamp", stop.get("timestamp_start", "")))
        header.append(ibisXml.value_element("TimeStampEventStart", stop.get("timestamp_start", "")))
        header.append(ibisXml.value_element("TimeStampEventEnd", stop.get("timestamp_end", "")))

    @staticmethod
    def _append_counting(parent, door_id, counts, open_state):
        counting = ET.SubElement(parent, "Counting")
        counting.append(ibisXml.value_element("DoorID", door_id))
        state = ET.SubElement(counting, "DoorState")
        state.append(ibisXml.value_element("OpenState", open_state))
        for object_class, in_key, out_key in OBJECT_CLASS_MAP:
            count = ET.SubElement(counting, "Count")
            count.append(ibisXml.text_element("ObjectClass", object_class))
            count.append(ibisXml.value_element("In", counts.get(in_key, 0)))
            count.append(ibisXml.value_element("Out", counts.get(out_key, 0)))

    @staticmethod
    def build_get_all_data(journey, stop, door_id, counts, open_state, sequential_number=1):
        root = ET.Element(IbisServerTask.BGS_ROOT)
        root.set("xmlns:xsi", IbisServerTask.BGS_XSI_NS)
        root.set("xsi:noNamespaceSchemaLocation", IbisServerTask.BGS_SCHEMA_LOCATION)

        service_journey = ET.SubElement(root, "PassengerCountingServiceJourney")
        IbisServerTask._append_header_journey(service_journey, journey)

        message = ET.SubElement(service_journey, "PassengerCountingMessage")
        IbisServerTask._append_header_data(message, journey)

        event = ET.SubElement(message, "PassengerCountingEvent")
        IbisServerTask._append_stop_information(event, stop)

        area = ET.SubElement(event, "CountingArea")
        area.append(ibisXml.text_element("AreaID", "00"))
        IbisServerTask._append_header_counting(area, stop, sequential_number)
        IbisServerTask._append_counting(area, door_id, counts, open_state)

        return ibisXml.to_bytes(root)

    def __init__(self, bind_host, port, door_id, device_info, core_handler,
                 journey_context_provider=None, counting_approach=APPROACH_PER_STOP_RESET,
                 subscription_config=None, notification_receivers=()):
        Task.__init__(self, name="IbisServer", time_sleep=0)
        self._door_id = door_id
        self._core = core_handler
        self._journey_context_provider = journey_context_provider
        self._sequential_number = 0

        subscription_manager = SubscriptionManager()
        counting_state_tracker = CountingStateTracker(door_id)

        pcs_service = PassengerCountingService(
            door_id, core_handler, self._timestamp,
            report=self._build_report(),
            subscription_manager=subscription_manager,
            counting_state_tracker=counting_state_tracker,
            counting_approach=counting_approach,
            class_map=class_map_from_config(appConfig.get('vdv', {}).get('object_classes')),
            counting_state_operations=vdvVersions.at_least(vdvVersions.pcs_version(appConfig), "2.1"))

        dm_service = DeviceManagementService(
            device_info, self._device_state, self._timestamp,
            services=service_versions(appConfig),
            subscription_manager=subscription_manager)

        sub_config = subscription_config or {}
        self._notification_task = NotificationTask(
            subscription_manager,
            pcs_service,
            counting_state_tracker,
            trigger=sub_config.get('notification_trigger', 'interval'),
            interval_secs=sub_config.get('notification_interval_secs', 5),
            journey_context_provider=journey_context_provider,
            device_management=dm_service)

        dispatcher = Dispatcher()
        dm_service.register(dispatcher)
        pcs_service.register(dispatcher)
        # Consumers subscribed to other services (e.g. the CIS) receive their notifications here.
        for receiver in notification_receivers:
            receiver.register(dispatcher)
        self._server = IbisHttpServer(bind_host, port, dispatcher)

    def get_notification_task(self):
        return self._notification_task

    def execute(self):
        self._server.handle_request()

    def _device_state(self):
        return "defective" if self._core.core_is_stopped() else "running"

    def _build_report(self):
        ftp = appConfig.get("ftp_upload", {})
        if not ftp.get("enabled", False):
            return None
        sender = SftpSender(ftp["url"], ftp["port"], ftp["user"], ftp["pwd"], ftp["dest_path"])

        def report(counts):
            moment = get_date_time()
            journey, stop = self._journey_context(moment)
            xml = self.build_get_all_data(journey, stop, self._door_id, counts,
                                          PassengerCountingService.open_state_of(self._core), self._next_sequential_number())
            filename = "PassengerCountingService_{}.xml".format(moment.strftime("%Y-%m-%d_%H-%M-%S"))
            sender.send(filename, xml)

        return report

    def _next_sequential_number(self):
        self._sequential_number += 1
        return self._sequential_number

    def _journey_context(self, moment):
        timestamp = ibisXml.format_datetime(moment, local_offset_seconds())
        context = self._journey_context_provider() if self._journey_context_provider is not None else None
        if context:
            return self.to_journey(context), self.to_stop(context, timestamp)
        return {}, {"timestamp_start": timestamp, "timestamp_end": timestamp}

    @staticmethod
    def _timestamp():
        return ibisXml.format_datetime(get_date_time(), local_offset_seconds())
