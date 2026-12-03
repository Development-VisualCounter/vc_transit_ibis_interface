import unittest
from datetime import datetime
from mock import patch, MagicMock

from Protocol.consume.taskTimeSync import TimeSyncTask, sntp_address_from


class _FakeCore(object):
    def __init__(self):
        self.written = None

    def write_date_time(self, value):
        self.written = value


class TestTimeSyncTask(unittest.TestCase):
    print "TestTimeSyncTask" #NOSONAR

    def test_execute_starts_browser_when_idle(self):
        print "test_execute_starts_browser_when_idle" #NOSONAR
        task = TimeSyncTask(_FakeCore())
        with patch.object(task, "_start_browser") as start:
            task.execute()
        self.assertEqual(start.call_count, 1)

    def test_execute_syncs_when_address_known(self):
        print "test_execute_syncs_when_address_known" #NOSONAR
        task = TimeSyncTask(_FakeCore())
        task._zeroconf = object()
        task._address = "10.0.0.1"
        with patch.object(task, "_sync") as sync:
            task.execute()
        self.assertEqual(sync.call_count, 1)

    @patch("zeroconf.ServiceBrowser")
    @patch("zeroconf.Zeroconf")
    def test_start_browser_creates_zeroconf(self, zeroconf_cls, browser_cls):
        print "test_start_browser_creates_zeroconf" #NOSONAR
        task = TimeSyncTask(_FakeCore())
        task._start_browser()
        self.assertIsNotNone(task._zeroconf)
        self.assertEqual(browser_cls.call_count, 1)

    @patch("Protocol.consume.taskTimeSync.socket.socket")
    def test_sync_updates_clock_and_core(self, socket_cls):
        print "test_sync_updates_clock_and_core" #NOSONAR
        core = _FakeCore()
        task = TimeSyncTask(core)
        task._address = "10.0.0.1"
        socket_cls.return_value.recvfrom.return_value = (b"\x00" * 48, None)
        with patch("Protocol.consume.taskTimeSync.TimeSyncTask.parse_receive_timestamp",
                   return_value=datetime(2026, 6, 3, 7, 0, 0)), \
             patch("Protocol.consume.taskTimeSync.set_date_time") as set_dt, \
             patch("Protocol.consume.taskTimeSync.local_offset_seconds", return_value=7200):
            task._sync()
        self.assertEqual(set_dt.call_count, 1)
        self.assertIsNotNone(core.written)

    @patch("Protocol.consume.taskTimeSync.socket.socket")
    def test_sync_swallows_errors(self, socket_cls):
        print "test_sync_swallows_errors" #NOSONAR
        task = TimeSyncTask(_FakeCore())
        task._address = "10.0.0.1"
        socket_cls.return_value.sendto.side_effect = Exception("network down")
        task._sync()

    def test_on_change_sets_address_from_info(self):
        print "test_on_change_sets_address_from_info" #NOSONAR
        from zeroconf import ServiceStateChange
        task = TimeSyncTask(_FakeCore())
        info = MagicMock()
        info.address = "\n\x00\x00\x01"
        info.port = 123
        info.properties = {}
        zeroconf = MagicMock()
        zeroconf.get_service_info.return_value = info
        with patch.object(task, "_sync"):
            task._on_change(zeroconf, "_t", "TimeService._t", ServiceStateChange.Added)
        self.assertEqual(task._address, "10.0.0.1")
        self.assertEqual(task._port, 123)

    def _address_after_announce(self, properties):
        from zeroconf import ServiceStateChange
        task = TimeSyncTask(_FakeCore())
        info = MagicMock()
        info.address = "\n\x00\x00\x01"
        info.port = 123
        info.properties = properties
        zeroconf = MagicMock()
        zeroconf.get_service_info.return_value = info
        with patch.object(task, "_sync"):
            task._on_change(zeroconf, "_t", "TimeService._t", ServiceStateChange.Added)
        return task._address

    def test_on_change_uses_sntp_server_property(self):
        print "test_on_change_uses_sntp_server_property" #NOSONAR
        self.assertEqual(self._address_after_announce({"sntp-server": "1.2.3.4"}), "1.2.3.4")

    def test_on_change_accepts_legacy_sntp_host_property(self):
        print "test_on_change_accepts_legacy_sntp_host_property" #NOSONAR
        self.assertEqual(self._address_after_announce({"sntp-host": "1.2.3.4"}), "1.2.3.4")

    def test_on_change_prefers_sntp_server_over_sntp_host(self):
        print "test_on_change_prefers_sntp_server_over_sntp_host" #NOSONAR
        properties = {"sntp-host": "5.6.7.8", "sntp-server": "1.2.3.4"}
        self.assertEqual(self._address_after_announce(properties), "1.2.3.4")

    def test_on_change_empty_sntp_server_falls_back_to_announce_address(self):
        print "test_on_change_empty_sntp_server_falls_back_to_announce_address" #NOSONAR
        self.assertEqual(self._address_after_announce({"sntp-server": " "}), "10.0.0.1")

    def test_sntp_address_from_without_properties(self):
        print "test_sntp_address_from_without_properties" #NOSONAR
        self.assertIsNone(sntp_address_from(None))
        self.assertIsNone(sntp_address_from({"ver": "2.1"}))

    def test_on_change_ignores_other_events(self):
        print "test_on_change_ignores_other_events" #NOSONAR
        from zeroconf import ServiceStateChange
        task = TimeSyncTask(_FakeCore())
        task._on_change(MagicMock(), "_t", "TimeService._t", ServiceStateChange.Removed)
        self.assertIsNone(task._address)

    def test_on_change_ignores_missing_info(self):
        print "test_on_change_ignores_missing_info" #NOSONAR
        from zeroconf import ServiceStateChange
        task = TimeSyncTask(_FakeCore())
        zeroconf = MagicMock()
        zeroconf.get_service_info.return_value = None
        task._on_change(zeroconf, "_t", "TimeService._t", ServiceStateChange.Added)
        self.assertIsNone(task._address)


if __name__ == "__main__":
    unittest.main()
