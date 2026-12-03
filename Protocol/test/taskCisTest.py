import unittest
from mock import patch, MagicMock

from Protocol.consume.taskCis import CisConsumerTask, MODE_POLL, MODE_SUBSCRIBE, REPLY_PATH

_SAMPLE = ('<CustomerInformationService.GetAllDataResponse><AllData>'
           '<VehicleRef><Value>9</Value></VehicleRef>'
           '</AllData></CustomerInformationService.GetAllDataResponse>')

_ACTIVE = ('<CustomerInformationService.SubscribeAllDataResponse>'
           '<Active><Value>true</Value></Active>'
           '</CustomerInformationService.SubscribeAllDataResponse>')

_INACTIVE = _ACTIVE.replace("true", "false")

_BASE = "http://10.0.0.1:8090/CustomerInformationService"


class _Clock(object):
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def _response(body):
    response = MagicMock()
    response.read.return_value = body
    return response


def _task(clock=None, mode=MODE_SUBSCRIBE):
    task = CisConsumerTask(reply_host="192.168.4.55", reply_port=8080, mode=mode,
                           resubscribe_seconds=60, clock=clock or _Clock())
    task._zeroconf = object()
    task._base_url = _BASE
    return task


def _urls(urlopen):
    urls = []
    for call in urlopen.call_args_list:
        target = call[0][0]
        urls.append(target if isinstance(target, str) else target.get_full_url())
    return urls


class TestCisConsumerTask(unittest.TestCase):
    print "TestCisConsumerTask" #NOSONAR

    def test_context_starts_empty(self):
        print "test_context_starts_empty" #NOSONAR
        self.assertEqual(CisConsumerTask().context(), {})

    def test_without_reply_address_mode_is_poll(self):
        print "test_without_reply_address_mode_is_poll" #NOSONAR
        self.assertEqual(CisConsumerTask()._mode, MODE_POLL)

    def test_execute_starts_browser_when_idle(self):
        print "test_execute_starts_browser_when_idle" #NOSONAR
        task = CisConsumerTask()
        with patch.object(task, "_start_browser") as start:
            task.execute()
        self.assertEqual(start.call_count, 1)

    def test_execute_does_nothing_without_cis(self):
        print "test_execute_does_nothing_without_cis" #NOSONAR
        task = _task()
        task._base_url = None
        with patch.object(task, "_subscribe") as subscribe, patch.object(task, "_poll") as poll:
            task.execute()
        self.assertEqual((subscribe.call_count, poll.call_count), (0, 0))

    @patch("zeroconf.ServiceBrowser")
    @patch("zeroconf.Zeroconf")
    def test_start_browser_creates_zeroconf(self, zeroconf_cls, browser_cls):
        print "test_start_browser_creates_zeroconf" #NOSONAR
        task = CisConsumerTask()
        task._start_browser()
        self.assertIsNotNone(task._zeroconf)
        self.assertEqual(browser_cls.call_count, 1)

    @patch("Protocol.consume.taskCis.urllib2.urlopen")
    def test_subscribed_does_not_poll(self, urlopen):
        print "test_subscribed_does_not_poll" #NOSONAR
        urlopen.return_value = _response(_ACTIVE)
        task = _task()
        task.execute()
        task.execute()
        self.assertTrue(task.subscribed())
        self.assertEqual(_urls(urlopen), [_BASE + "/SubscribeAllData"])

    @patch("Protocol.consume.taskCis.urllib2.urlopen")
    def test_subscribe_request_carries_reply_address(self, urlopen):
        print "test_subscribe_request_carries_reply_address" #NOSONAR
        urlopen.return_value = _response(_ACTIVE)
        _task().execute()
        body = urlopen.call_args[0][0].data
        if not isinstance(body, str):
            body = body.decode("utf-8")
        for text in ("192.168.4.55", "8080", REPLY_PATH, "CustomerInformationService.SubscribeAllDataRequest"):
            self.assertIn(text, body)

    @patch("Protocol.consume.taskCis.urllib2.urlopen")
    def test_resubscribes_after_interval(self, urlopen):
        print "test_resubscribes_after_interval" #NOSONAR
        urlopen.return_value = _response(_ACTIVE)
        clock = _Clock()
        task = _task(clock)
        task.execute()
        clock.now += 59
        task.execute()
        clock.now += 1
        task.execute()
        self.assertEqual(_urls(urlopen), [_BASE + "/SubscribeAllData"] * 2)

    @patch("Protocol.consume.taskCis.urllib2.urlopen")
    def test_refused_subscription_falls_back_to_polling(self, urlopen):
        print "test_refused_subscription_falls_back_to_polling" #NOSONAR
        urlopen.side_effect = [_response(_INACTIVE), _response(_SAMPLE)]
        task = _task()
        task.execute()
        self.assertFalse(task.subscribed())
        self.assertEqual(_urls(urlopen), [_BASE + "/SubscribeAllData", _BASE + "/GetAllData"])
        self.assertEqual(task.context()["vehicle_id"], "9")

    @patch("Protocol.consume.taskCis.urllib2.urlopen")
    def test_subscribe_error_falls_back_to_polling(self, urlopen):
        print "test_subscribe_error_falls_back_to_polling" #NOSONAR
        urlopen.side_effect = [Exception("404"), _response(_SAMPLE)]
        task = _task()
        task.execute()
        self.assertFalse(task.subscribed())
        self.assertEqual(task.context()["vehicle_id"], "9")

    @patch("Protocol.consume.taskCis.urllib2.urlopen")
    def test_lost_subscription_falls_back_to_polling(self, urlopen):
        print "test_lost_subscription_falls_back_to_polling" #NOSONAR
        clock = _Clock()
        task = _task(clock)
        urlopen.side_effect = [_response(_ACTIVE), _response(_INACTIVE), _response(_SAMPLE)]
        task.execute()
        clock.now += 60
        task.execute()
        self.assertFalse(task.subscribed())
        self.assertEqual(_urls(urlopen)[-1], _BASE + "/GetAllData")

    @patch("Protocol.consume.taskCis.urllib2.urlopen")
    def test_while_polling_retries_subscription_every_cycle(self, urlopen):
        print "test_while_polling_retries_subscription_every_cycle" #NOSONAR
        urlopen.side_effect = [_response(_INACTIVE), _response(_SAMPLE), _response(_ACTIVE)]
        task = _task()
        task.execute()
        task.execute()
        self.assertTrue(task.subscribed())
        self.assertEqual(_urls(urlopen), [_BASE + "/SubscribeAllData", _BASE + "/GetAllData",
                                          _BASE + "/SubscribeAllData"])

    @patch("Protocol.consume.taskCis.urllib2.urlopen")
    def test_refused_subscription_warns_once(self, urlopen):
        print "test_refused_subscription_warns_once" #NOSONAR
        urlopen.side_effect = [_response(_INACTIVE), _response(_SAMPLE)] * 2
        task = _task()
        with patch("Protocol.consume.taskCis.log") as log:
            task.execute()
            task.execute()
        self.assertEqual(log.warning.call_count, 1)

    @patch("Protocol.consume.taskCis.urllib2.urlopen")
    def test_poll_mode_never_subscribes(self, urlopen):
        print "test_poll_mode_never_subscribes" #NOSONAR
        urlopen.return_value = _response(_SAMPLE)
        task = _task(mode=MODE_POLL)
        task.execute()
        task.execute()
        self.assertEqual(_urls(urlopen), [_BASE + "/GetAllData"] * 2)

    @patch("Protocol.consume.taskCis.urllib2.urlopen", side_effect=Exception("boom"))
    def test_poll_swallows_errors_and_logs_once(self, urlopen):
        print "test_poll_swallows_errors_and_logs_once" #NOSONAR
        task = _task(mode=MODE_POLL)
        with patch("Protocol.consume.taskCis.log") as log:
            task.execute()
            task.execute()
        self.assertEqual(task.context(), {})
        self.assertEqual(log.error.call_count, 1)

    def test_on_change_added_sets_base_url_and_executes(self):
        print "test_on_change_added_sets_base_url_and_executes" #NOSONAR
        from zeroconf import ServiceStateChange
        task = CisConsumerTask()
        task._zeroconf = object()
        info = MagicMock()
        info.address = "\n\x00\x00\x01"
        info.port = 8090
        zeroconf = MagicMock()
        zeroconf.get_service_info.return_value = info
        with patch.object(task, "_poll") as poll:
            task._on_change(zeroconf, "_t", "CustomerInformationService._t", ServiceStateChange.Added)
        self.assertEqual(task._base_url, _BASE)
        self.assertEqual(poll.call_count, 1)

    def test_on_change_ignores_missing_info(self):
        print "test_on_change_ignores_missing_info" #NOSONAR
        from zeroconf import ServiceStateChange
        task = CisConsumerTask()
        zeroconf = MagicMock()
        zeroconf.get_service_info.return_value = None
        task._on_change(zeroconf, "_t", "CustomerInformationService._t", ServiceStateChange.Added)
        self.assertIsNone(task._base_url)

    def test_on_change_removed_clears_cis_and_context(self):
        print "test_on_change_removed_clears_cis_and_context" #NOSONAR
        from zeroconf import ServiceStateChange
        task = _task()
        task._subscribed = True
        task._context = {"vehicle_id": "9"}
        task._on_change(MagicMock(), "_t", "CustomerInformationService._t", ServiceStateChange.Removed)
        self.assertIsNone(task._base_url)
        self.assertFalse(task.subscribed())
        self.assertEqual(task.context(), {})

    def test_on_change_ignores_other_services(self):
        print "test_on_change_ignores_other_services" #NOSONAR
        from zeroconf import ServiceStateChange
        task = _task()
        task._on_change(MagicMock(), "_t", "TimeService._t", ServiceStateChange.Removed)
        self.assertEqual(task._base_url, _BASE)


if __name__ == "__main__":
    unittest.main()
