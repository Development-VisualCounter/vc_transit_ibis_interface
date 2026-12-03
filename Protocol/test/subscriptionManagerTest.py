import unittest
from xml.etree import ElementTree as ET
from mock import patch, MagicMock
from Utils import ibisXml
from Protocol.publish.subscriptionManager import SubscriptionManager, Subscriber


def _operation_and_active(payload):
    root = ET.fromstring(payload)
    active = [element for element in root.iter() if element.tag.split("}")[-1] == "Active"]
    return ibisXml.operation_name(root), ibisXml.first_value(active[0]) if active else None


SUBSCRIBE_XML = (
    '<SubscribeRequest>'
    '<Client-IP-Address><Value>192.168.1.100</Value></Client-IP-Address>'
    '<ReplyPort><Value>9090</Value></ReplyPort>'
    '<ReplyPath><Value>/callback</Value></ReplyPath>'
    '</SubscribeRequest>'
)


class TestSubscriber(unittest.TestCase):

    def test_matches_same_info(self):
        sub = Subscriber("192.168.1.1", "8080", "/cb")
        self.assertTrue(sub.matches("192.168.1.1", "8080", "/cb"))

    def test_does_not_match_different_ip(self):
        sub = Subscriber("192.168.1.1", "8080", "/cb")
        self.assertFalse(sub.matches("192.168.1.2", "8080", "/cb"))

    def test_url_format(self):
        sub = Subscriber("10.0.0.1", "9090", "/notify")
        self.assertEqual(sub.url, "http://10.0.0.1:9090/notify")


class TestSubscriptionManager(unittest.TestCase):

    def test_subscribe_all_data(self):
        mgr = SubscriptionManager()
        self.assertTrue(mgr.subscribe_all_data("10.0.0.1", "8080", "/cb"))
        self.assertTrue(mgr.has_all_data_subscribers())

    def test_subscribe_all_data_duplicate(self):
        mgr = SubscriptionManager()
        mgr.subscribe_all_data("10.0.0.1", "8080", "/cb")
        mgr.subscribe_all_data("10.0.0.1", "8080", "/cb")
        mgr.unsubscribe_all_data("10.0.0.1", "8080", "/cb")
        self.assertFalse(mgr.has_all_data_subscribers())

    def test_unsubscribe_all_data(self):
        mgr = SubscriptionManager()
        mgr.subscribe_all_data("10.0.0.1", "8080", "/cb")
        self.assertTrue(mgr.unsubscribe_all_data("10.0.0.1", "8080", "/cb"))
        self.assertFalse(mgr.has_all_data_subscribers())

    def test_unsubscribe_all_data_not_found(self):
        mgr = SubscriptionManager()
        self.assertFalse(mgr.unsubscribe_all_data("10.0.0.1", "8080", "/cb"))

    def test_subscribe_counting_state(self):
        mgr = SubscriptionManager()
        self.assertTrue(mgr.subscribe_counting_state("10.0.0.1", "8080", "/state"))
        self.assertTrue(mgr.has_counting_state_subscribers())

    def test_unsubscribe_counting_state(self):
        mgr = SubscriptionManager()
        mgr.subscribe_counting_state("10.0.0.1", "8080", "/state")
        self.assertTrue(mgr.unsubscribe_counting_state("10.0.0.1", "8080", "/state"))
        self.assertFalse(mgr.has_counting_state_subscribers())

    @patch("Protocol.publish.subscriptionManager.urllib2.urlopen")
    def test_notify_all_data_posts_to_subscribers(self, mock_urlopen):
        mock_response = MagicMock()
        mock_urlopen.return_value = mock_response
        mgr = SubscriptionManager()
        mgr.subscribe_all_data("10.0.0.1", "8080", "/cb")
        mgr.notify_all_data("<xml/>")
        mock_urlopen.assert_called_once()

    @patch("Protocol.publish.subscriptionManager.urllib2.urlopen")
    def test_notify_all_data_handles_failure(self, mock_urlopen):
        mock_urlopen.side_effect = Exception("connection refused")
        mgr = SubscriptionManager()
        mgr.subscribe_all_data("10.0.0.1", "8080", "/cb")
        mgr.notify_all_data("<xml/>")

    def test_parse_subscriber_info(self):
        ip, port, path = SubscriptionManager.parse_subscriber_info(SUBSCRIBE_XML)
        self.assertEqual(ip, "192.168.1.100")
        self.assertEqual(port, "9090")
        self.assertEqual(path, "/callback")


class TestSubscriptionManagerTopics(unittest.TestCase):

    def _manager_without_timer(self):
        mgr = SubscriptionManager()
        calls = []
        mgr.notify_later = lambda topic, build_xml, subscriber=None: calls.append((topic, build_xml, subscriber))
        return mgr, calls

    def test_topics_are_independent(self):
        mgr = SubscriptionManager()
        mgr.subscribe("DeviceStatus", "10.0.0.1", "8080", "/cb")
        self.assertTrue(mgr.has_subscribers("DeviceStatus"))
        self.assertFalse(mgr.has_subscribers("ServiceStatus"))
        self.assertFalse(mgr.has_all_data_subscribers())

    def test_subscriber_info_strips_values(self):
        body = SUBSCRIBE_XML.replace("192.168.1.100", " 192.168.1.100 ")
        self.assertEqual(SubscriptionManager.subscriber_info(body), ("192.168.1.100", "9090", "/callback"))

    def test_subscriber_info_rejects_missing_fields(self):
        self.assertIsNone(SubscriptionManager.subscriber_info("<SubscribeRequest/>"))
        self.assertIsNone(SubscriptionManager.subscriber_info(SUBSCRIBE_XML.replace("9090", "abc")))
        self.assertIsNone(SubscriptionManager.subscriber_info("not xml"))
        self.assertIsNone(SubscriptionManager.subscriber_info(None))

    def test_handle_subscribe_registers_and_schedules_initial_notification(self):
        mgr, calls = self._manager_without_timer()
        build_xml = lambda: "<xml/>"
        response = mgr.handle_subscribe("DeviceManagementService", "DeviceStatus", SUBSCRIBE_XML, build_xml)
        self.assertEqual(_operation_and_active(response),
                         ("DeviceManagementService.SubscribeDeviceStatusResponse", "true"))
        self.assertTrue(mgr.has_subscribers("DeviceStatus"))
        self.assertEqual(len(calls), 1)
        topic, scheduled, subscriber = calls[0]
        self.assertEqual(topic, "DeviceStatus")
        self.assertIs(scheduled, build_xml)
        self.assertEqual(subscriber.url, "http://192.168.1.100:9090/callback")

    def test_handle_subscribe_invalid_body_is_inactive(self):
        mgr, calls = self._manager_without_timer()
        response = mgr.handle_subscribe("PassengerCountingService", "AllData", "<SubscribeRequest/>", lambda: "")
        self.assertEqual(_operation_and_active(response)[1], "false")
        self.assertFalse(mgr.has_all_data_subscribers())
        self.assertEqual(calls, [])

    def test_handle_unsubscribe_reports_removal(self):
        mgr, _ = self._manager_without_timer()
        mgr.handle_subscribe("PassengerCountingService", "AllData", SUBSCRIBE_XML, lambda: "")
        removed = mgr.handle_unsubscribe("PassengerCountingService", "AllData", SUBSCRIBE_XML)
        self.assertEqual(_operation_and_active(removed),
                         ("PassengerCountingService.UnsubscribeAllDataResponse", "true"))
        again = mgr.handle_unsubscribe("PassengerCountingService", "AllData", SUBSCRIBE_XML)
        self.assertEqual(_operation_and_active(again)[1], "false")

    def test_notify_later_to_one_subscriber_posts_once(self):
        mgr = SubscriptionManager()
        posted = []
        mgr._post = lambda url, xml_data, label: posted.append((url, xml_data, label))
        mgr.subscribe("AllData", "10.0.0.2", "8080", "/other")
        subscriber = Subscriber("10.0.0.1", "8080", "/cb")
        import Protocol.publish.subscriptionManager as module
        original_delay = module.INITIAL_NOTIFICATION_DELAY_SECS
        module.INITIAL_NOTIFICATION_DELAY_SECS = 0
        try:
            mgr.notify_later("AllData", lambda: "<xml/>", subscriber)
            import time
            deadline = time.time() + 2
            while not posted and time.time() < deadline:
                time.sleep(0.01)
        finally:
            module.INITIAL_NOTIFICATION_DELAY_SECS = original_delay
        self.assertEqual(posted, [("http://10.0.0.1:8080/cb", "<xml/>", "AllData")])


if __name__ == "__main__":
    unittest.main()
