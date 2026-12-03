import json
import os
from Utils.logSupport import log
from collections import OrderedDict
BASE_CONFIG_DIR = '/home/transitIBISInterface/Config'

VERSION = "1.0"


class ConfigManager(object):

    def __init__(self):
        self._appconfig_path = os.path.join(BASE_CONFIG_DIR, 'app_config.json')
        self._pcsconfig_path = os.path.join(BASE_CONFIG_DIR, 'pcs_config.json')
        self._app_config = OrderedDict()
        self._pcs_config = OrderedDict()
        self._pcs_config_map = OrderedDict()

        self._parse_app_config()
        self._parse_pcs_config()

    def _parse_app_config(self):
        if os.path.exists(self._appconfig_path):
            with open(self._appconfig_path, 'r') as fd:
                self._app_config = json.load(fd, object_pairs_hook=OrderedDict)

            log.info("{} --> {} appconfig succesfully parsed".format(self.__class__.__name__, self._appconfig_path))
            log.debug("{} -->{}".format(self.__class__.__name__, json.dumps(self._app_config, indent=2)))
        else:
            log.error("{} --> {} appconfig file no exists".format(self.__class__.__name__, self._appconfig_path))

    def _parse_pcs_config(self):
        if os.path.exists(self._pcsconfig_path):
            with open(self._pcsconfig_path, 'r') as fd:
                self._pcs_config = json.load(fd, object_pairs_hook=OrderedDict)

            log.info("{} --> {} pcsconfig succesfully parsed".format(self.__class__.__name__, self._pcsconfig_path))
            self._pcs_config_map = self._pcs_config['PCS']

            if self._pcs_config_map:
                log.info("{} --> pcsConfigMap available".format(self.__class__.__name__))
                log.debug("{} -->{}".format(self.__class__.__name__, json.dumps(self._pcs_config_map, indent=2)))
        else:
            log.error("{} --> {}  pcsconfig file no exists".format(self.__class__.__name__, self._pcsconfig_path))

    def get_app_config(self):
        return self._app_config

    def get_pcs_config(self):
        return self._pcs_config

    def get_pcs_config_map(self):
        return self._pcs_config_map


config = ConfigManager()

appConfig = config.get_app_config()
pcsConfig = config.get_pcs_config()
pcsConfigMap = config.get_pcs_config_map()
