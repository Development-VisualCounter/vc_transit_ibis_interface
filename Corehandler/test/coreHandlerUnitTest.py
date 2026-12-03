import unittest
from mock import patch
from Corehandler.classCoreHandler import CoreHandler, Counts

_VERSION = "IDS$model$1.0$2.0$3.0$SER123$"
_COUNTS = ("0000000010" "0000000005"
           "0012" "0004" "0001" "0002" "0003" "0008"
           "0008" "0002" "0000" "0001" "0001" "0008")


def _ok_send(cmd):
    if "V0000" in cmd:
        return True, _VERSION
    return True, "Closed"


class TestCounts(unittest.TestCase):
    print "TestCounts" #NOSONAR

    def test_dump_returns_independent_copy(self):
        print "test_dump_returns_independent_copy" #NOSONAR
        counts = Counts()
        counts.fill_counts({"Adult In": 5})
        dumped = counts.dump_counts()
        dumped["Adult In"] = 99
        self.assertEqual(counts.dump_counts()["Adult In"], 5)

    def test_reset_zeroes_counts(self):
        print "test_reset_zeroes_counts" #NOSONAR
        counts = Counts()
        counts.fill_counts({"Adult In": 5})
        counts.reset_counts()
        self.assertEqual(counts.dump_counts()["Adult In"], 0)


class TestCoreHandlerUnit(unittest.TestCase):
    print "TestCoreHandlerUnit" #NOSONAR

    def _build(self, send=_ok_send):
        with patch.object(CoreHandler, "_send_command", side_effect=send), \
             patch("Corehandler.classCoreHandler.time.sleep"):
            return CoreHandler()

    def test_init_raises_when_core_down(self):
        print "test_init_raises_when_core_down" #NOSONAR
        with patch.object(CoreHandler, "_send_command", return_value=(False, None)):
            self.assertRaises(OSError, CoreHandler)

    def test_get_version_and_serial(self):
        print "test_get_version_and_serial" #NOSONAR
        handler = self._build()
        self.assertEqual(handler.get_serial_number(), "SER123")
        self.assertEqual(handler.get_version()["SOFTWARE"], "1.0")

    def test_start_counting_resets_counters(self):
        print "test_start_counting_resets_counters" #NOSONAR
        commands = []

        def send(cmd):
            commands.append(cmd)
            return _ok_send(cmd)

        with patch.object(CoreHandler, "_send_command", side_effect=send), \
             patch("Corehandler.classCoreHandler.time.sleep"):
            handler = CoreHandler()
            commands[:] = []
            result = handler.start_counting()

        self.assertTrue(result)
        sent = "".join(commands)
        self.assertIn("I0000", sent)
        self.assertIn("C0000", sent)
        self.assertLess(sent.index("I0000"), sent.index("C0000"))

    def test_counts_dict_parses_payload(self):
        print "test_counts_dict_parses_payload" #NOSONAR
        def send(cmd):
            if "V0000" in cmd:
                return True, _VERSION
            if "JN" in cmd:
                return True, _COUNTS
            return True, "Closed"

        with patch.object(CoreHandler, "_send_command", side_effect=send), \
             patch("Corehandler.classCoreHandler.time.sleep"):
            handler = CoreHandler()
            counts = handler.counts_dict()

        self.assertEqual(counts["Adult In"], 12)
        self.assertEqual(counts["Global In"], 10)

    def test_counts_dict_returns_empty_on_failure(self):
        print "test_counts_dict_returns_empty_on_failure" #NOSONAR
        def send(cmd):
            if "V0000" in cmd:
                return True, _VERSION
            if "JN" in cmd:
                return False, None
            return True, "Closed"

        with patch.object(CoreHandler, "_send_command", side_effect=send), \
             patch("Corehandler.classCoreHandler.time.sleep"):
            handler = CoreHandler()
            self.assertEqual(handler.counts_dict(), {})

    def test_write_date_time_raises_on_error_response(self):
        print "test_write_date_time_raises_on_error_response" #NOSONAR
        handler = self._build()
        handler._send_command = lambda cmd: (True, "E")
        self.assertRaises(OSError, handler.write_date_time, "090000010620")

    def test_read_door_state_returns_payload(self):
        print "test_read_door_state_returns_payload" #NOSONAR
        handler = self._build()
        handler._send_command = lambda cmd: (True, "Opened")
        self.assertEqual(handler.read_door_state(), "Opened")


if __name__ == "__main__":
    unittest.main()
