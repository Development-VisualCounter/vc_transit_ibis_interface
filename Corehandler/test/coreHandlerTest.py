import os
import time
import unittest
from datetime import datetime
from Corehandler.classCoreHandler import CoreHandler


class TestCoreHandlerMethods(unittest.TestCase):
    print "TestCoreHandlerMethods" #NOSONAR
    core_handler = CoreHandler()
    _RESTART_CORE_SERVICE = "systemctl restart transit.service"

    def test_getVersion(self):
        print "test_getVersion" #NOSONAR

        result = self.core_handler.get_serial_number()

        self.assertIsNotNone(result, msg="test_getVersion")

    def test_getSerialNumber(self):
        print "test_getSerialNumber" #NOSONAR

        result = self.core_handler.get_serial_number()

        self.assertIsNotNone(result, msg="test_getSerialNumber")

    def test_getDoorState(self):
        print "test_getDoorState" #NOSONAR

        os.system(self._RESTART_CORE_SERVICE)
        time.sleep(20)
        self.core_handler = CoreHandler()
        time.sleep(5)
        door_state = self.core_handler.read_door_state()

        self.assertEqual(door_state, 'Closed', msg="test_getDoorState")

    def test_startCount(self):
        print "test_startCount" #NOSONAR

        os.system(self._RESTART_CORE_SERVICE)
        time.sleep(20)
        self.core_handler = CoreHandler()
        result = self.core_handler.start_count()

        self.assertTrue(result, msg="test_startCount")

    def test_startCountWithDoorOpen(self):
        print "test_startCountWithDoorOpen" #NOSONAR

        os.system(self._RESTART_CORE_SERVICE)
        time.sleep(20)
        self.core_handler = CoreHandler()
        self.core_handler.start_count()
        time.sleep(5)
        result = self.core_handler.start_count()

        self.assertTrue(not result, msg="test_startCountWithDoorOpen")

    def test_stopCount(self):
        print "test_stopCount" #NOSONAR

        os.system(self._RESTART_CORE_SERVICE)
        time.sleep(20)
        self.core_handler = CoreHandler()
        self.core_handler.start_count()
        time.sleep(5)
        result = self.core_handler.stop_count()

        self.assertTrue(result, msg="test_stopCount")

    def test_stopCountWithDoorClosed(self):
        print "test_stopCountWithDoorClosed" #NOSONAR

        os.system(self._RESTART_CORE_SERVICE)
        time.sleep(20)
        self.core_handler = CoreHandler()
        result = self.core_handler.stop_count()

        self.assertTrue(not result, msg="test_stopCountWithDoorClosed")

    def test_initWithoutCore(self):
        print "test_initWithoutCore" #NOSONAR

        os.system("systemctl stop transit.service")
        time.sleep(20)
        try:
            self.core_handler = CoreHandler()
            self.fail ("test_initWithoutCore")
        except Exception:
            pass
        finally:
            os.system(self._RESTART_CORE_SERVICE)
            time.sleep(5)

    def test_stopCore(self):
        print "test_stopCore" #NOSONAR

        os.system("systemctl stop transit.service")
        time.sleep(20)
        result = self.core_handler.core_is_stopped()

        self.assertTrue(result,  msg="test_stopCore")
        os.system(self._RESTART_CORE_SERVICE)
        time.sleep(5)

    def test_readCounts(self):
        print "test_readCounts" #NOSONAR

        os.system(self._RESTART_CORE_SERVICE)
        time.sleep(20)
        self.core_handler = CoreHandler()
        result = self.core_handler.read_counts()

        self.assertIsNotNone(result, msg="test_readCounts")

    def test_resetCounts(self):
        print "test_resetCounts" #NOSONAR

        os.system(self._RESTART_CORE_SERVICE)
        time.sleep(20)
        self.core_handler = CoreHandler()
        result = self.core_handler.reset_counts()

        self.assertIsNotNone(result, msg="test_resetCounts")

    def test_parseCounts(self):
        print "test_parseCounts" #NOSONAR

        os.system(self._RESTART_CORE_SERVICE)
        time.sleep(20)
        self.core_handler = CoreHandler()
        counts = self.core_handler.read_counts()
        time.sleep(5)
        result = self.core_handler.parse_counts(counts)

        self.assertIsNotNone(result, msg="test_parseCounts")

    def test_writeDateTime(self):
        print "test_writeDateTime" #NOSONAR

        os.system(self._RESTART_CORE_SERVICE)
        time.sleep(20)
        self.core_handler = CoreHandler()
        now = datetime.now()
        date_time = now.strftime('%H%M%S%d%m%Y')
        test_date = datetime(1991, 1, 1)
        self.core_handler.write_date_time(test_date.strftime('%H%M%S%d%m%Y'))
        time.sleep(5)

        self.assertGreater(now, datetime.now(), msg="test_writeDateTime")
        self.core_handler.write_date_time(date_time)