from collections import OrderedDict
import unittest
import os
import socket
import json


from InitService.initService import get_door_by_ip, initialize_service, dump_versions_to_file
from Corehandler.classCoreHandler import CoreHandler

class TestInitServiceMethods(unittest.TestCase):
    print "TestInitServiceMethods" #NOSONAR

    def test_get_door_by_ip(self):
        print "test_get_door_by_ip" #NOSONAR

        result = get_door_by_ip()

        self.assertIsNotNone(result, msg = "test_get_door_by_ip")

    def test_initializeService(self):
        print "test_initializeService" #NOSONAR

        result = initialize_service(get_door_by_ip(), CoreHandler())

        self.assertTrue(result, msg="test_initializeService")

    def test_initializeServiceWithoutDoor(self):
        print "test_initializeServiceWithoutDoor" #NOSONAR
        result = initialize_service(None, None)

        self.assertIsNone(result, msg="test_initializeServiceWithoutDoor")

    def test_dumpVersionsToFile(self):
        print "test_dumpVersionsToFile" #NOSONAR

        core_handler = CoreHandler()
        serial_number = core_handler.get_serial_number()
        file_path = '/root/versions_' + serial_number + '.json'
        if os.path.exists(file_path):
            os.remove(file_path)
        dump_versions_to_file(get_door_by_ip(), core_handler)

        self.assertTrue(os.path.exists(file_path), msg="test_dumpVersionsToFile")

    def test_dumpVersionsToFileWithExistingFile(self):
        print "test_dumpVersionsToFileWithExistingFile" #NOSONAR

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.connect(('127.0.0.1', 90))
            sock.sendall("get command=00001V0000\n\0")
            answer = sock.recv(1024)
            answer = answer.strip()
            core_version = answer.split('$')[3]
            alg_version = answer.split('$')[4]
        finally:
            sock.close()

        core_handler = CoreHandler()
        serial_number = core_handler.get_serial_number()
        file_path = '/root/versions_' + serial_number + '.json'

        f = open(file_path)
        data_version = json.load(f, object_pairs_hook=OrderedDict)
        data_version['UPDATE_VERSION'] = '1.0'
        data_version['CORE_version'] = core_version
        data_version['ALG_version'] = alg_version
        data_version['PACKAGE_NUMBER'] = '10.0'

        with open(file_path, 'w+') as fd:
            json.dump(data_version, fd, indent=4)

        dump_versions_to_file(get_door_by_ip(), core_handler)

        self.assertTrue(os.path.exists(file_path), msg="test_dumpVersionsToFileWithExistingFile")