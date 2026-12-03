import unittest
import tempfile
import os
from mock import patch
import time
from datetime import datetime
from Utils.clockSupport import get_date_time, Clock, set_date_time, local_offset_seconds

class TestClockMethods(unittest.TestCase):
    print "TestClockMethods" #NOSONAR

    def test_clock_advances_time(self):
        print "test_clock_advances_time" #NOSONAR

        clock = Clock()
        time_before = get_date_time()
        clock.start()
        time.sleep(1.2)
        time_after = get_date_time()
        self.assertGreater(time_after, time_before, msg="test_clock_advances_time")

    def test_set_date_time(self):
        print "test_set_date_time" #NOSONAR

        with tempfile.NamedTemporaryFile(mode="w", suffix=".bashrc", delete=False) as f:
            f.write('export CURRENT_SYSTEM_TIME="old"\n')
            tmp_path = f.name

        with patch("os.path.expanduser", return_value=tmp_path):
            set_date_time(datetime(2024, 6, 15, 10, 30, 0))

        with open(tmp_path) as f:
            self.assertIn('export CURRENT_SYSTEM_TIME="15-06-2024 10:30:00.000000"', f.read())

        os.unlink(tmp_path)

    @patch("Utils.clockSupport.time")
    def test_local_offset_seconds_dst(self, time_mod):
        print "test_local_offset_seconds_dst" #NOSONAR
        time_mod.localtime.return_value.tm_isdst = 1
        time_mod.daylight = 1
        time_mod.altzone = -7200
        self.assertEqual(local_offset_seconds(), 7200)

    @patch("Utils.clockSupport.time")
    def test_local_offset_seconds_standard(self, time_mod):
        print "test_local_offset_seconds_standard" #NOSONAR
        time_mod.localtime.return_value.tm_isdst = 0
        time_mod.timezone = -3600
        self.assertEqual(local_offset_seconds(), 3600)