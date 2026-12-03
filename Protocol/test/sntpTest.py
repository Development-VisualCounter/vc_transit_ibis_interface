import unittest
import struct
import calendar
import datetime

from Protocol.consume.taskTimeSync import TimeSyncTask


def _response_with_receive(moment):
    seconds = calendar.timegm(moment.timetuple()) + TimeSyncTask.NTP_EPOCH_OFFSET
    ntp_timestamp = seconds << 32
    return struct.pack("!B B b b I I 4s Q Q Q Q",
                       0, 0, 0, 0, 0, 0, b"\x00\x00\x00\x00", 0, 0, ntp_timestamp, 0)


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
