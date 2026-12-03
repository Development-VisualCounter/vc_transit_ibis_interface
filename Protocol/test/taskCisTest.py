import unittest
from mock import patch, MagicMock

from Protocol.consume.taskCis import CisConsumerTask

_SAMPLE = ('<CustomerInformationService.GetAllDataResponse><AllData>'
           '<VehicleRef><Value>9</Value></VehicleRef>'
           '</AllData></CustomerInformationService.GetAllDataResponse>')


class TestCisConsumerTask(unittest.TestCase):
    print "TestCisConsumerTask" #NOSONAR

    def test_context_starts_empty(self):
        print "test_context_starts_empty" #NOSONAR
        self.assertEqual(CisConsumerTask().context(), {})

    def test_execute_starts_browser_when_idle(self):
        print "test_execute_starts_browser_when_idle" #NOSONAR
        task = CisConsumerTask()
        with patch.object(task, "_start_browser") as start:
            task.execute()
        self.assertEqual(start.call_count, 1)

    def test_execute_polls_when_url_known(self):
        print "test_execute_polls_when_url_known" #NOSONAR
        task = CisConsumerTask()
        task._zeroconf = object()
        task._url = "http://x/y"
        with patch.object(task, "_poll") as poll:
            task.execute()
        self.assertEqual(poll.call_count, 1)

    @patch("zeroconf.ServiceBrowser")
    @patch("zeroconf.Zeroconf")
    def test_start_browser_creates_zeroconf(self, zeroconf_cls, browser_cls):
        print "test_start_browser_creates_zeroconf" #NOSONAR
        task = CisConsumerTask()
        task._start_browser()
        self.assertIsNotNone(task._zeroconf)
        self.assertEqual(browser_cls.call_count, 1)

    @patch("Protocol.consume.taskCis.urllib2.urlopen")
    def test_poll_updates_context(self, urlopen):
        print "test_poll_updates_context" #NOSONAR
        response = MagicMock()
        response.read.return_value = _SAMPLE
        urlopen.return_value = response
        task = CisConsumerTask()
        task._url = "http://x/CustomerInformationService/GetAllData"
        task._poll()
        self.assertEqual(task.context()["vehicle_id"], "9")

    @patch("Protocol.consume.taskCis.urllib2.urlopen", side_effect=Exception("boom"))
    def test_poll_swallows_errors(self, urlopen):
        print "test_poll_swallows_errors" #NOSONAR
        task = CisConsumerTask()
        task._url = "http://x"
        task._poll()
        self.assertEqual(task.context(), {})

    def test_on_change_sets_url_from_info(self):
        print "test_on_change_sets_url_from_info" #NOSONAR
        from zeroconf import ServiceStateChange
        task = CisConsumerTask()
        info = MagicMock()
        info.address = "\n\x00\x00\x01"
        info.port = 8080
        zeroconf = MagicMock()
        zeroconf.get_service_info.return_value = info
        with patch.object(task, "_poll"):
            task._on_change(zeroconf, "_t", "CustomerInformationService._t", ServiceStateChange.Added)
        self.assertIn("10.0.0.1:8080", task._url)

    def test_on_change_ignores_missing_info(self):
        print "test_on_change_ignores_missing_info" #NOSONAR
        from zeroconf import ServiceStateChange
        task = CisConsumerTask()
        zeroconf = MagicMock()
        zeroconf.get_service_info.return_value = None
        task._on_change(zeroconf, "_t", "CustomerInformationService._t", ServiceStateChange.Added)
        self.assertIsNone(task._url)

    def test_on_change_ignores_other_events(self):
        print "test_on_change_ignores_other_events" #NOSONAR
        from zeroconf import ServiceStateChange
        task = CisConsumerTask()
        task._on_change(MagicMock(), "_t", "CustomerInformationService._t", ServiceStateChange.Removed)
        self.assertIsNone(task._url)


if __name__ == "__main__":
    unittest.main()
