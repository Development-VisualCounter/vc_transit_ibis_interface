from xml.etree import ElementTree as ET

from Utils import ibisXml

SERVICE = "DeviceManagementService"

DEVICE_INFORMATION = "DeviceInformation"
DEVICE_STATUS = "DeviceStatus"
DEVICE_ERROR_MESSAGES = "DeviceErrorMessages"
SERVICE_INFORMATION = "ServiceInformation"
SERVICE_STATUS = "ServiceStatus"


class DeviceManagementService(object):

    def __init__(self, device_info, status_provider, timestamp_provider,
                 services=None, subscription_manager=None):
        self._device_info = device_info
        self._status_provider = status_provider
        self._timestamp = timestamp_provider
        self._services = services or []
        self._subscription_manager = subscription_manager
        self._last_state = None

    def register(self, dispatcher):
        base = "/" + SERVICE
        operations = [
            ("GetDeviceInformation", self.get_device_information),
            ("GetDeviceConfiguration", self.get_device_configuration),
            ("GetDeviceStatus", self.get_device_status),
            ("GetDeviceErrorMessages", self.get_device_error_messages),
            ("GetServiceInformation", self.get_service_information),
            ("GetServiceStatus", self.get_service_status),
        ]
        for name, handler in operations:
            dispatcher.register("GET", base + "/" + name, handler)
            dispatcher.register("POST", base + "/" + name, handler)

        if self._subscription_manager is None:
            return
        for topic, build_xml in self._topics():
            dispatcher.register("POST", base + "/Subscribe" + topic, self._subscribe_handler(topic, build_xml))
            dispatcher.register("POST", base + "/Unsubscribe" + topic, self._unsubscribe_handler(topic))

    def get_device_information(self, body=None):
        root, data = self._response("GetDeviceInformation")
        data.append(self._device_information_element())
        return ibisXml.to_bytes(root)

    def get_device_configuration(self, body=None):
        root, data = self._response("GetDeviceConfiguration")
        data.append(ibisXml.value_element("DeviceID", self._device_info["device_id"]))
        return ibisXml.to_bytes(root)

    def get_device_status(self, body=None):
        root, data = self._response("GetDeviceStatus")
        data.append(ibisXml.text_element("DeviceState", self._status_provider()))
        return ibisXml.to_bytes(root)

    def get_device_error_messages(self, body=None):
        root, _ = self._response("GetDeviceErrorMessages")
        return ibisXml.to_bytes(root)

    def get_service_information(self, body=None):
        root, data = self._response("GetServiceInformation")
        service_list = ET.SubElement(data, "ServiceInformationList")
        for name, version in self._services:
            information = ET.SubElement(service_list, "ServiceInformation")
            information.append(self._service_specification("Service", name, version))
            information.append(ibisXml.value_element("Autostart", "true"))
        return ibisXml.to_bytes(root)

    def get_service_status(self, body=None):
        root, data = self._response("GetServiceStatus")
        service_list = ET.SubElement(data, "ServiceSpecificationWithStateList")
        state = self._status_provider()
        for name, version in self._services:
            with_state = ET.SubElement(service_list, "ServiceSpecificationWithState")
            with_state.append(self._service_specification("ServiceSpecification", name, version))
            with_state.append(ibisXml.text_element("ServiceState", state))
        return ibisXml.to_bytes(root)

    def notify_status_changes(self):
        manager = self._subscription_manager
        if manager is None:
            return
        if not (manager.has_subscribers(DEVICE_STATUS) or manager.has_subscribers(SERVICE_STATUS)):
            self._last_state = None
            return
        state = self._status_provider()
        changed = self._last_state is not None and state != self._last_state
        self._last_state = state
        if changed:
            manager.notify(DEVICE_STATUS, self.get_device_status())
            manager.notify(SERVICE_STATUS, self.get_service_status())

    def _topics(self):
        return [
            (DEVICE_INFORMATION, self.get_device_information),
            (DEVICE_STATUS, self.get_device_status),
            (DEVICE_ERROR_MESSAGES, self.get_device_error_messages),
            (SERVICE_INFORMATION, self.get_service_information),
            (SERVICE_STATUS, self.get_service_status),
        ]

    def _subscribe_handler(self, topic, build_xml):
        def handler(body=None):
            return self._subscription_manager.handle_subscribe(SERVICE, topic, body, build_xml)
        return handler

    def _unsubscribe_handler(self, topic):
        def handler(body=None):
            return self._subscription_manager.handle_unsubscribe(SERVICE, topic, body)
        return handler

    def _response(self, operation):
        root = ibisXml.response_root("{}.{}Response".format(SERVICE, operation))
        data = ET.SubElement(root, "{}.{}ResponseData".format(SERVICE, operation))
        data.append(ibisXml.value_element("TimeStamp", self._timestamp()))
        return root, data

    @staticmethod
    def _service_specification(tag, name, version):
        specification = ET.Element(tag)
        specification.append(ibisXml.text_element("ServiceName", name))
        specification.append(ibisXml.value_element("IBIS-IP-Version", version))
        return specification

    def _device_information_element(self):
        info = ET.Element("DeviceInformation")
        info.append(ibisXml.value_element("DeviceName", self._device_info["device_name"]))
        info.append(ibisXml.value_element("Manufacturer", self._device_info["manufacturer"]))
        info.append(ibisXml.value_element("SerialNumber", self._device_info["serial_number"]))
        info.append(ibisXml.text_element("DeviceClass", self._device_info["device_class"]))
        info.append(self._data_version_list())
        info.append(ibisXml.value_element("WebInterfaceAddress", self._device_info["web_interface_address"]))
        return info

    def _data_version_list(self):
        version_list = ET.Element("DataVersionList")
        for data_type, version_ref in self._device_info.get("data_versions", []):
            version = ET.SubElement(version_list, "DataVersion")
            version.append(ibisXml.value_element("DataType", data_type))
            version.append(ibisXml.value_element("VersionRef", version_ref))
        return version_list
