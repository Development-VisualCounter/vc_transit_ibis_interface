import unittest
from xml.etree import ElementTree as ET

from Utils import ibisXml
from Protocol.publish.ibisHttpServer import Dispatcher
from Protocol.publish.deviceManagementService import DeviceManagementService
from Protocol.publish.subscriptionManager import SubscriptionManager

_SERVICES = [("PassengerCountingService", "2.1"), ("DeviceManagementService", "2.1")]

_TOPICS = ("DeviceInformation", "DeviceStatus", "DeviceErrorMessages", "ServiceInformation", "ServiceStatus")

_SUBSCRIBE_BODY = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<DeviceManagementService.SubscribeDeviceStatusRequest>'
    '<Client-IP-Address><Value>192.168.4.10</Value></Client-IP-Address>'
    '<ReplyPort><Value>8765</Value></ReplyPort>'
    '<ReplyPath><Value>/DeviceManagementService/DeviceStatus</Value></ReplyPath>'
    '</DeviceManagementService.SubscribeDeviceStatusRequest>'
)

_DEVICE_INFO = {
    "device_name": "APC",
    "manufacturer": "VisualCounter",
    "serial_number": "0007600012",
    "device_class": "APC",
    "device_id": "12",
    "web_interface_address": "http://192.168.1.10:8080",
    "data_versions": [("Software", "1000"), ("Firmware", "0200")],
}


def _find_local(root, localname):
    for element in root.iter():
        if element.tag.split("}")[-1] == localname:
            return element
    return None


def _build_service(state="running", manager=None):
    return DeviceManagementService(
        _DEVICE_INFO,
        status_provider=lambda: state,
        timestamp_provider=lambda: "2026-06-03T09:03:05+02:00",
        services=_SERVICES,
        subscription_manager=manager)


def _children(root, localname):
    return [element for element in root.iter() if element.tag.split("}")[-1] == localname]


def _record(manager, method_name):
    # Replaces a manager method on the instance so no HTTP or Timer runs; returns the call log.
    calls = []
    setattr(manager, method_name, lambda *args, **kwargs: calls.append(args))
    return calls


class TestDeviceManagementServiceMethods(unittest.TestCase):
    print "TestDeviceManagementServiceMethods" #NOSONAR

    def test_get_device_status(self):
        print "test_get_device_status" #NOSONAR
        root = ET.fromstring(_build_service("running").get_device_status())
        self.assertEqual(ibisXml.operation_name(root), "DeviceManagementService.GetDeviceStatusResponse")
        self.assertEqual(_find_local(root, "DeviceState").text, "running")
        self.assertEqual(ibisXml.first_value(_find_local(root, "TimeStamp")), "2026-06-03T09:03:05+02:00")

    def test_get_device_status_reflects_provider(self):
        print "test_get_device_status_reflects_provider" #NOSONAR
        root = ET.fromstring(_build_service("defective").get_device_status())
        self.assertEqual(_find_local(root, "DeviceState").text, "defective")

    def test_get_device_configuration(self):
        print "test_get_device_configuration" #NOSONAR
        root = ET.fromstring(_build_service().get_device_configuration())
        self.assertEqual(ibisXml.operation_name(root), "DeviceManagementService.GetDeviceConfigurationResponse")
        self.assertEqual(ibisXml.first_value(_find_local(root, "DeviceID")), "12")

    def test_get_device_information(self):
        print "test_get_device_information" #NOSONAR
        root = ET.fromstring(_build_service().get_device_information())
        self.assertEqual(ibisXml.operation_name(root), "DeviceManagementService.GetDeviceInformationResponse")
        self.assertEqual(ibisXml.first_value(_find_local(root, "DeviceName")), "APC")
        self.assertEqual(ibisXml.first_value(_find_local(root, "SerialNumber")), "0007600012")
        self.assertEqual(_find_local(root, "DeviceClass").text, "APC")
        self.assertEqual(ibisXml.first_value(_find_local(root, "WebInterfaceAddress")), "http://192.168.1.10:8080")

    def test_get_device_information_lists_data_versions(self):
        print "test_get_device_information_lists_data_versions" #NOSONAR
        root = ET.fromstring(_build_service().get_device_information())
        versions = [element for element in root.iter() if element.tag.split("}")[-1] == "DataVersion"]
        self.assertEqual(len(versions), 2)

    def test_get_device_error_messages(self):
        print "test_get_device_error_messages" #NOSONAR
        root = ET.fromstring(_build_service().get_device_error_messages())
        self.assertEqual(ibisXml.operation_name(root), "DeviceManagementService.GetDeviceErrorMessagesResponse")
        self.assertIsNotNone(_find_local(root, "TimeStamp"))

    def test_register_wires_four_get_routes(self):
        print "test_register_wires_four_get_routes" #NOSONAR
        dispatcher = Dispatcher()
        _build_service().register(dispatcher)
        for operation in ("GetDeviceInformation", "GetDeviceConfiguration", "GetDeviceStatus", "GetDeviceErrorMessages"):
            status, _, _ = dispatcher.dispatch("GET", "/DeviceManagementService/" + operation, "")
            self.assertEqual(status, 200)

    def test_register_wires_four_post_routes_ignoring_body(self):
        print "test_register_wires_four_post_routes_ignoring_body" #NOSONAR
        dispatcher = Dispatcher()
        _build_service().register(dispatcher)
        for operation in ("GetDeviceInformation", "GetDeviceConfiguration", "GetDeviceStatus", "GetDeviceErrorMessages"):
            body = '<?xml version="1.0" encoding="UTF-8"?>\n<DeviceManagementService.{}Request/>'.format(operation)
            status, _, payload = dispatcher.dispatch("POST", "/DeviceManagementService/" + operation, body)
            self.assertEqual(status, 200)
            self.assertEqual(ibisXml.operation_name(ET.fromstring(payload)),
                             "DeviceManagementService.{}Response".format(operation))

    def test_post_get_device_status_matches_get(self):
        print "test_post_get_device_status_matches_get" #NOSONAR
        dispatcher = Dispatcher()
        _build_service("running").register(dispatcher)
        _, _, payload = dispatcher.dispatch(
            "POST", "/DeviceManagementService/GetDeviceStatus", "<DeviceManagementService.GetDeviceStatusRequest/>")
        self.assertEqual(_find_local(ET.fromstring(payload), "DeviceState").text, "running")

    def test_unimplemented_operation_is_404(self):
        print "test_unimplemented_operation_is_404" #NOSONAR
        dispatcher = Dispatcher()
        _build_service().register(dispatcher)
        status, _, _ = dispatcher.dispatch("POST", "/DeviceManagementService/RestartDevice", "")
        self.assertEqual(status, 404)

    def test_get_service_information_lists_services(self):
        print "test_get_service_information_lists_services" #NOSONAR
        root = ET.fromstring(_build_service().get_service_information())
        self.assertEqual(ibisXml.operation_name(root), "DeviceManagementService.GetServiceInformationResponse")
        names = [element.text for element in _children(root, "ServiceName")]
        self.assertEqual(names, ["PassengerCountingService", "DeviceManagementService"])
        versions = [ibisXml.first_value(element) for element in _children(root, "IBIS-IP-Version")]
        self.assertEqual(versions, ["2.1", "2.1"])
        self.assertEqual([ibisXml.first_value(e) for e in _children(root, "Autostart")], ["true", "true"])

    def test_get_service_status_reflects_provider(self):
        print "test_get_service_status_reflects_provider" #NOSONAR
        root = ET.fromstring(_build_service("defective").get_service_status())
        self.assertEqual(ibisXml.operation_name(root), "DeviceManagementService.GetServiceStatusResponse")
        self.assertEqual([e.text for e in _children(root, "ServiceState")], ["defective", "defective"])
        self.assertEqual(len(_children(root, "ServiceSpecificationWithState")), 2)

    def test_service_operations_accept_get_and_post(self):
        print "test_service_operations_accept_get_and_post" #NOSONAR
        dispatcher = Dispatcher()
        _build_service().register(dispatcher)
        for operation in ("GetServiceInformation", "GetServiceStatus"):
            for method in ("GET", "POST"):
                body = "" if method == "GET" else "<DeviceManagementService.{}Request/>".format(operation)
                status, _, _ = dispatcher.dispatch(method, "/DeviceManagementService/" + operation, body)
                self.assertEqual(status, 200)

    def test_subscriptions_not_registered_without_manager(self):
        print "test_subscriptions_not_registered_without_manager" #NOSONAR
        dispatcher = Dispatcher()
        _build_service().register(dispatcher)
        status, _, _ = dispatcher.dispatch("POST", "/DeviceManagementService/SubscribeDeviceStatus", _SUBSCRIBE_BODY)
        self.assertEqual(status, 404)

    def test_subscribe_and_unsubscribe_all_topics(self):
        print "test_subscribe_and_unsubscribe_all_topics" #NOSONAR
        manager = SubscriptionManager()
        dispatcher = Dispatcher()
        _build_service(manager=manager).register(dispatcher)
        notify_later = _record(manager, "notify_later")
        for topic in _TOPICS:
            status, _, payload = dispatcher.dispatch(
                "POST", "/DeviceManagementService/Subscribe" + topic, _SUBSCRIBE_BODY)
            root = ET.fromstring(payload)
            self.assertEqual(status, 200)
            self.assertEqual(ibisXml.operation_name(root),
                             "DeviceManagementService.Subscribe{}Response".format(topic))
            self.assertEqual(ibisXml.first_value(_find_local(root, "Active")), "true")
            self.assertTrue(manager.has_subscribers(topic))
        self.assertEqual([call[0] for call in notify_later], list(_TOPICS))
        for topic in _TOPICS:
            status, _, payload = dispatcher.dispatch(
                "POST", "/DeviceManagementService/Unsubscribe" + topic, _SUBSCRIBE_BODY)
            self.assertEqual(status, 200)
            self.assertEqual(ibisXml.first_value(_find_local(ET.fromstring(payload), "Active")), "true")
            self.assertFalse(manager.has_subscribers(topic))

    def test_subscribe_without_reply_data_is_inactive(self):
        print "test_subscribe_without_reply_data_is_inactive" #NOSONAR
        manager = SubscriptionManager()
        dispatcher = Dispatcher()
        _build_service(manager=manager).register(dispatcher)
        status, _, payload = dispatcher.dispatch(
            "POST", "/DeviceManagementService/SubscribeDeviceStatus", "<DeviceManagementService.SubscribeDeviceStatusRequest/>")
        self.assertEqual(status, 200)
        self.assertEqual(ibisXml.first_value(_find_local(ET.fromstring(payload), "Active")), "false")
        self.assertFalse(manager.has_subscribers("DeviceStatus"))

    def test_notify_status_changes_only_on_change(self):
        print "test_notify_status_changes_only_on_change" #NOSONAR
        state = {"value": "running"}
        manager = SubscriptionManager()
        manager.subscribe("DeviceStatus", "192.168.4.10", "8765", "/DeviceManagementService/DeviceStatus")
        service = DeviceManagementService(
            _DEVICE_INFO, lambda: state["value"], lambda: "2026-06-03T09:03:05+02:00",
            services=_SERVICES, subscription_manager=manager)
        notify = _record(manager, "notify")
        service.notify_status_changes()
        service.notify_status_changes()
        self.assertEqual(notify, [])
        state["value"] = "defective"
        service.notify_status_changes()
        self.assertEqual([call[0] for call in notify], ["DeviceStatus", "ServiceStatus"])

    def test_notify_status_changes_skips_core_without_subscribers(self):
        print "test_notify_status_changes_skips_core_without_subscribers" #NOSONAR
        calls = []
        service = DeviceManagementService(
            _DEVICE_INFO, lambda: calls.append(1) or "running", lambda: "2026-06-03T09:03:05+02:00",
            services=_SERVICES, subscription_manager=SubscriptionManager())
        service.notify_status_changes()
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
