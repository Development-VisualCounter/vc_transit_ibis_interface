import unittest
from datetime import datetime
from mock import patch, MagicMock

from Protocol.publish.taskIbisServer import IbisServerTask

_MOMENT = datetime(2026, 6, 3, 9, 0, 0)
_DEVICE_INFO = {
    "device_name": "APC", "manufacturer": "VC", "device_class": "APC",
    "web_interface_address": "", "serial_number": "SER1", "device_id": "1",
    "data_versions": [("Software", "1.0"), ("Firmware", "2.0"), ("Algorithm", "3.0")],
}


class _FakeCore(object):
    def __init__(self, stopped=False, door="Opened"):
        self._stopped = stopped
        self._door = door

    def core_is_stopped(self):
        return self._stopped

    def read_door_state(self):
        return self._door

    def counts_dict(self):
        return {"Adult In": 1}


def _make_task(core=None, provider=None):
    return IbisServerTask("127.0.0.1", 8080, "1", _DEVICE_INFO,
                          core or _FakeCore(), journey_context_provider=provider)


class TestIbisServerTask(unittest.TestCase):
    print "TestIbisServerTask" #NOSONAR

    def test_execute_delegates_to_server(self):
        print "test_execute_delegates_to_server" #NOSONAR
        task = _make_task()
        task._server = MagicMock()
        task.execute()
        self.assertEqual(task._server.handle_request.call_count, 1)

    def test_device_state_running(self):
        print "test_device_state_running" #NOSONAR
        self.assertEqual(_make_task(_FakeCore(stopped=False))._device_state(), "running")

    def test_device_state_defective(self):
        print "test_device_state_defective" #NOSONAR
        self.assertEqual(_make_task(_FakeCore(stopped=True))._device_state(), "defective")

    def test_timestamp_has_offset(self):
        print "test_timestamp_has_offset" #NOSONAR
        self.assertRegexpMatches(_make_task()._timestamp(), r"T\d\d:\d\d:\d\d[+-]\d\d:\d\d")

    def test_sequential_number_increments(self):
        print "test_sequential_number_increments" #NOSONAR
        task = _make_task()
        self.assertEqual([task._next_sequential_number() for _ in range(3)], [1, 2, 3])

    def test_journey_context_without_provider(self):
        print "test_journey_context_without_provider" #NOSONAR
        journey, stop = _make_task()._journey_context(_MOMENT)
        self.assertEqual(journey, {})
        self.assertIn("timestamp_start", stop)

    def test_journey_context_with_provider(self):
        print "test_journey_context_with_provider" #NOSONAR
        provider = lambda: {"vehicle_id": "9", "service_journey_id": "7",
                            "stop_ref": "100", "destination": "X"}
        journey, stop = _make_task(provider=provider)._journey_context(_MOMENT)
        self.assertEqual(journey["vehicle_id"], "9")
        self.assertEqual(stop["stop_ref"], "100")

    def test_notification_task_always_created(self):
        print "test_notification_task_always_created" #NOSONAR
        task = _make_task()
        notification = task.get_notification_task()
        self.assertIsNotNone(notification)
        self.assertIsNotNone(notification._device_management)

    def test_build_report_none_when_ftp_disabled(self):
        print "test_build_report_none_when_ftp_disabled" #NOSONAR
        self.assertIsNone(_make_task()._build_report())

    @patch("Protocol.publish.taskIbisServer.SftpSender")
    def test_build_report_sends_when_ftp_enabled(self, sender_cls):
        print "test_build_report_sends_when_ftp_enabled" #NOSONAR
        ftp = {"enabled": True, "url": "h", "port": 22, "user": "u", "pwd": "p", "dest_path": "d"}
        with patch.dict("Protocol.publish.taskIbisServer.appConfig", {"ftp_upload": ftp}):
            task = _make_task()
            report = task._build_report()
            report({"Adult In": 1})
        self.assertEqual(sender_cls.return_value.send.call_count, 1)


if __name__ == "__main__":
    unittest.main()
