import logging
from logging.handlers import RotatingFileHandler
from collections import OrderedDict
import json
import os
from clockSupport import get_date_time

logging.basicConfig()
logging.root.setLevel(logging.NOTSET)
logging.basicConfig(level=logging.NOTSET)

NOTHING = 0
DEBUG = 5
EXTRA_DEBUG = 6
DEEP_DEBUG = 7

logLevelsDict = {
            0: NOTHING,
            1: logging.CRITICAL,
            2: logging.ERROR,
            3: logging.WARNING,
            4: logging.INFO,
            5: DEBUG,
            6: EXTRA_DEBUG,
            7: DEEP_DEBUG
}

LOGGER_PATH = "/var/log/transit_ibis_if.log"
FORMAT = '%(levelname)s %(message)s'


BASE_CONFIG_DIR = '/home/transitIBISInterface/Config'


def _resolve_app_config_path():
    return os.path.join(BASE_CONFIG_DIR, 'app_config.json')


class Logger(object):

    def __init__(self, path=LOGGER_PATH):
        self._log_path = path
        self.log_level = NOTHING
        self._rotating_file_handler = RotatingFileHandler(self._log_path,
                                                          encoding='UTF-8',
                                                          maxBytes=1000000,
                                                          backupCount=5)
        app_config_path = _resolve_app_config_path()
        if os.path.exists(app_config_path):
            self._load_parameters(app_config_path)

        self._check_level_debug()

        self._log = logging.getLogger(__name__)
        formatter = logging.Formatter(FORMAT)
        self._rotating_file_handler.setFormatter(formatter)
        self._log.addHandler(self._rotating_file_handler)

    def _load_parameters(self, config_path):
        with open(config_path) as fd:
            data = json.load(fd, object_pairs_hook=OrderedDict)
        self.log_level = data['log_level']

    def _check_level_debug(self):
        if self.log_level >= 5:
            logging.basicConfig(format=FORMAT, level=logging.DEBUG)
        else:
            logging.basicConfig(format=FORMAT, level=logLevelsDict[self.log_level])

    def _timestamp(self):
        date = get_date_time()
        return date.strftime("%d-%m-%Y %H:%M:%S.") + "{:06d}".format(date.microsecond)

    def extra_debug(self, text):
        if self.log_level >= EXTRA_DEBUG:
            self._log.debug("EXTRA {} {}".format(self._timestamp(), text))

    def deep_debug(self, text):
        if self.log_level >= DEEP_DEBUG:
            self._log.debug("DEEP {} {}".format(self._timestamp(), text))

    def debug(self, text):
        if self.log_level >= DEBUG:
            self._log.debug("{} {}".format(self._timestamp(), text))

    def info(self, text):
        self._log.info("{} {}".format(self._timestamp(), text))

    def warning(self, text):
        self._log.warning("{} {}".format(self._timestamp(), text))

    def error(self, text):
        self._log.error("{} {}".format(self._timestamp(), text))

    def critical(self, text):
        self._log.critical("{} {}".format(self._timestamp(), text))


log = Logger()
