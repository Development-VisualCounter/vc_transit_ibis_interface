import unittest
import struct
import calendar
import datetime

from Protocol.consume import taskTimeSync
from Protocol.consume.taskTimeSync import TimeSyncTask, poll_exponent


def _response_with_receive(moment):
    seconds = calendar.timegm(moment.timetuple()) + TimeSyncTask.NTP_EPOCH_OFFSET
    ntp_timestamp = seconds << 32
    return struct.pack("!B B b b I I 4s Q Q Q Q",
                       0, 0, 0, 0, 0, 0, b"\x00\x00\x00\x00", 0, 0, ntp_timestamp, 0)


def _reply(poll, stratum=1):
    seconds = calendar.timegm((2026, 6, 3, 9, 3, 5)) + TimeSyncTask.NTP_EPOCH_OFFSET
    return struct.pack("!B B b b I I 4s Q Q Q Q", 0x24, stratum, poll, 0, 0, 0, b"LOCL", 0, 0, seconds << 32, 0)


class _FakeCore(object):
    def write_date_time(self, value):
        pass


class _FakeSocketModule(object):
    """Stands for the socket module: each sync takes the next answer (POLL, or an exception)."""
    AF_INET = SOCK_DGRAM = 0

    def __init__(self, answer):
        self.answer = answer
        self.sent_polls = []

    def socket(self, *args):
        return self

    def settimeout(self, seconds):
        pass

    def sendto(self, packet, address):
        self.sent_polls.append(struct.unpack("!b", packet[2:3])[0])

    def recvfrom(self, size):
        data = self.answer(self.sent_polls[-1])
        return data, None

    def close(self):
        pass


class TestServerPoll(unittest.TestCase):

    def setUp(self):
        self._saved = (taskTimeSync.socket, taskTimeSync.set_date_time)
        taskTimeSync.set_date_time = lambda moment: None

    def tearDown(self):
        taskTimeSync.socket, taskTimeSync.set_date_time = self._saved

    def _task(self, answer, poll_seconds=1024):
        taskTimeSync.socket = self.net = _FakeSocketModule(answer)
        return TimeSyncTask(_FakeCore(), poll_seconds=poll_seconds, sntp_override="10.0.0.1")

    def _seconds_between_syncs(self, task):
        task.execute()
        done = len(self.net.sent_polls)
        seconds = 0
        while len(self.net.sent_polls) == done:
            task.execute()
            seconds += 1
        return seconds

    def test_poll_exponent(self):
        self.assertEqual([4, 6, 9, 10, 10, 16, 17],
                         [poll_exponent(s) for s in (16, 64, 600, 1024, 2047, 86400, 200000)])

    def test_configured_interval_is_sent(self):
        task = self._task(_reply)
        task.execute()
        self.assertEqual([10], self.net.sent_polls)

    def test_server_that_copies_keeps_the_configured_interval(self):
        # 600 s is sent as 9 (512 s); getting the 9 back must not turn 600 into 512.
        self.assertEqual(600, self._seconds_between_syncs(self._task(_reply, poll_seconds=600)))

    def test_server_value_is_followed(self):
        self.assertEqual(16, self._seconds_between_syncs(self._task(lambda sent: _reply(4))))
        self.assertEqual(64, self._seconds_between_syncs(self._task(lambda sent: _reply(6))))
        self.assertEqual(4096, self._seconds_between_syncs(self._task(lambda sent: _reply(12))))

    def test_values_out_of_range_and_refusals_are_not_followed(self):
        for answer in (lambda sent: _reply(0), lambda sent: _reply(3), lambda sent: _reply(18),
                       lambda sent: _reply(-1), lambda sent: _reply(6, stratum=0)):
            self.assertEqual(1024, self._seconds_between_syncs(self._task(answer)))

    def test_back_to_the_configured_interval(self):
        task = self._task(lambda sent: _reply(6))
        task.execute()
        self.net.answer = _reply
        task._sync()
        self.assertEqual(1024, task._interval)

    def test_failed_sync_keeps_the_interval(self):
        task = self._task(lambda sent: _reply(6))
        task.execute()
        self.net.answer = lambda sent: b""
        task._sync()
        self.assertEqual(64, task._interval)
        self.assertEqual(64, task._seconds_left)


class TestSntpMethods(unittest.TestCase):
    print "TestSntpMethods" #NOSONAR

    def test_request_packet_is_48_bytes(self):
        print "test_request_packet_is_48_bytes" #NOSONAR
        self.assertEqual(len(TimeSyncTask.request_packet()), 48)

    def test_request_packet_is_client_mode_v4(self):
        print "test_request_packet_is_client_mode_v4" #NOSONAR
        first_byte = struct.unpack("!B", TimeSyncTask.request_packet()[:1])[0]
        self.assertEqual((first_byte >> 3) & 0b111, 4)
        self.assertEqual(first_byte & 0b111, 3)

    def test_parse_receive_timestamp(self):
        print "test_parse_receive_timestamp" #NOSONAR
        moment = datetime.datetime(2026, 6, 3, 9, 3, 5)
        parsed = TimeSyncTask.parse_receive_timestamp(_response_with_receive(moment))
        self.assertEqual(parsed, moment)

    def test_parse_rejects_short_response(self):
        print "test_parse_rejects_short_response" #NOSONAR
        self.assertRaises(ValueError, TimeSyncTask.parse_receive_timestamp, b"\x00" * 10)

    def test_to_core_datetime_format(self):
        print "test_to_core_datetime_format" #NOSONAR
        moment = datetime.datetime(2026, 6, 3, 9, 3, 5)
        self.assertEqual(TimeSyncTask.to_core_datetime(moment), "09030503062026")


if __name__ == "__main__":
    unittest.main()
