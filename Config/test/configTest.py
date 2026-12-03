import unittest
import os
from collections import OrderedDict
from Config.config import appConfig, pcsConfig, pcsConfigMap, VERSION, ConfigManager
from Config.config import BASE_CONFIG_DIR


class TestConfigMethods(unittest.TestCase):
    print "TestConfigMethods" #NOSONAR

    def test_configAppconfig(self):
        print "test_configAppconfig" #NOSONAR

        self.assertIsNotNone(appConfig, msg="test_configAppconfig")

    def test_configPcsConfig(self):
        print "test_configPcsConfig" #NOSONAR

        self.assertIsNotNone(pcsConfig, msg="test_configPcsConfig")

    def test_configPcsConfigMap(self):
        print "test_configPcsConfigMap" #NOSONAR

        self.assertIsNotNone(pcsConfigMap, msg="test_configPcsConfigMap")

    def test_configVERSION(self):
        print "test_configVERSION" #NOSONAR

        self.assertIsNotNone(VERSION, msg="test_configVERSION")

    def test_noAppconfigFile(self):
        print "test_noAppconfigFile" #NOSONAR
        app_config_path = os.path.join(BASE_CONFIG_DIR, 'app_config.json')
        app_config_bak = app_config_path + '.bak'
        os.rename(app_config_path, app_config_bak)
        config = ConfigManager()
        app_config_test = config.get_app_config()

        os.rename(app_config_bak, app_config_path)

        self.assertEqual(app_config_test, OrderedDict(), msg="test_noAppconfigFile")

    def test_noPcsconfigFile(self):
        print "test_noPcsconfigFile" #NOSONAR

        pcs_config_path = os.path.join(BASE_CONFIG_DIR, 'pcs_config.json')
        pcs_config_bak = pcs_config_path + '.bak'
        os.rename(pcs_config_path, pcs_config_bak)
        config = ConfigManager()
        pcs_config_test = config.get_pcs_config()

        os.rename(pcs_config_bak, pcs_config_path)

        self.assertEqual(pcs_config_test, OrderedDict(),  msg="test_noPcsconfigFile")

    def test_noPcsconfigmapFile(self):
        print "test_noPcsconfigmapFile" #NOSONAR

        pcs_config_path = os.path.join(BASE_CONFIG_DIR, 'pcs_config.json')
        pcs_config_bak = pcs_config_path + '.bak'
        os.rename(pcs_config_path, pcs_config_bak)
        config = ConfigManager()
        pcs_config_map_test = config.get_pcs_config_map()

        os.rename(pcs_config_bak, pcs_config_path)

        self.assertEqual(pcs_config_map_test, OrderedDict(), msg="test_noPcsconfigmapFile")
