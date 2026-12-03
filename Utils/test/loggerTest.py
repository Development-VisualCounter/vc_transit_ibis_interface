import unittest
import os
import json
from collections import OrderedDict
from Utils.logSupport import Logger


class TestLoggerMethods(unittest.TestCase):
    print "TestLoggerMethods" #NOSONAR

    _LOGGER_PATH = "/var/log/transit_ibis_if_TEST.log"
    _APP_CONFIG_PATH = '/home/transitIBISInterface/Config/app_config.json'

    def _set_log_level(self, level):
        with open(self._APP_CONFIG_PATH) as f:
            data = json.load(f, object_pairs_hook=OrderedDict)
        data['log_level'] = level
        with open(self._APP_CONFIG_PATH, 'w') as fd:
            json.dump(data, fd, indent=4)

    def test_logInfo(self):
        print "test_logInfo" #NOSONAR

        if os.path.exists(self._LOGGER_PATH):
            os.remove(self._LOGGER_PATH)

        auxlog = Logger(self._LOGGER_PATH)
        auxlog.info("test_logInfo")

        self.assertTrue(os.path.exists(self._LOGGER_PATH), msg='test_logInfo')
        os.remove(self._LOGGER_PATH)

    def test_logCritical(self):
        print "test_logCritical" #NOSONAR

        if os.path.exists(self._LOGGER_PATH):
            os.remove(self._LOGGER_PATH)

        auxlog = Logger(self._LOGGER_PATH)
        auxlog.critical("test_logCritical")

        self.assertTrue(os.path.exists(self._LOGGER_PATH), msg='test_logCritical')
        os.remove(self._LOGGER_PATH)

    def test_logError(self):
        print "test_logError" #NOSONAR

        if os.path.exists(self._LOGGER_PATH):
            os.remove(self._LOGGER_PATH)

        auxlog = Logger(self._LOGGER_PATH)
        auxlog.error("test_logError")

        self.assertTrue(os.path.exists(self._LOGGER_PATH), msg='test_logError')
        os.remove(self._LOGGER_PATH)

    def test_logWarning(self):
        print "test_logWarning" #NOSONAR

        if os.path.exists(self._LOGGER_PATH):
            os.remove(self._LOGGER_PATH)

        auxlog = Logger(self._LOGGER_PATH)
        auxlog.warning("test_logWarning")

        self.assertTrue(os.path.exists(self._LOGGER_PATH), msg='test_logWarning')
        os.remove(self._LOGGER_PATH)

    def test_logDebug(self):
        print "test_logDebug" #NOSONAR

        self._set_log_level(8)

        if os.path.exists(self._LOGGER_PATH):
            os.remove(self._LOGGER_PATH)

        auxlog = Logger(self._LOGGER_PATH)
        auxlog.debug("test_logDebug")

        self.assertTrue(os.path.exists(self._LOGGER_PATH), msg='test_logDebug')
        os.remove(self._LOGGER_PATH)

        self._set_log_level(4)

    def test_logDeepDebug(self):
        print "test_logDeepDebug" #NOSONAR

        self._set_log_level(8)

        if os.path.exists(self._LOGGER_PATH):
            os.remove(self._LOGGER_PATH)

        auxlog = Logger(self._LOGGER_PATH)
        auxlog.deep_debug("test_logDeepDebug")

        self.assertTrue(os.path.exists(self._LOGGER_PATH), msg='test_logDeepDebug')
        os.remove(self._LOGGER_PATH)

        self._set_log_level(4)

    def test_logExtraDebug(self):
        print "test_logExtraDebug" #NOSONAR

        self._set_log_level(8)

        if os.path.exists(self._LOGGER_PATH):
            os.remove(self._LOGGER_PATH)

        auxlog = Logger(self._LOGGER_PATH)
        auxlog.extra_debug("test_logExtraDebug")

        self.assertTrue(os.path.exists(self._LOGGER_PATH), msg='test_logExtraDebug')
        os.remove(self._LOGGER_PATH)

        self._set_log_level(4)
