import unittest
from mock import patch

from Protocol.publish.ibisDiscovery import IbisDiscovery


class TestIbisDiscovery(unittest.TestCase):
    print "TestIbisDiscovery" #NOSONAR

    @patch("Protocol.publish.ibisDiscovery.ServiceInfo")
    @patch("Protocol.publish.ibisDiscovery.Zeroconf")
    def test_publish_registers_each_service(self, zeroconf_cls, info_cls):
        print "test_publish_registers_each_service" #NOSONAR
        discovery = IbisDiscovery("door1", "10.0.0.1", 8080,
                                  ["PassengerCountingService", "DeviceManagementService"])
        discovery.publish()
        self.assertEqual(zeroconf_cls.return_value.register_service.call_count, 2)

    @patch("Protocol.publish.ibisDiscovery.ServiceInfo")
    @patch("Protocol.publish.ibisDiscovery.Zeroconf")
    def test_close_unregisters_and_closes(self, zeroconf_cls, info_cls):
        print "test_close_unregisters_and_closes" #NOSONAR
        discovery = IbisDiscovery("door1", "10.0.0.1", 8080, ["PassengerCountingService"])
        discovery.publish()
        discovery.close()
        self.assertEqual(zeroconf_cls.return_value.unregister_service.call_count, 1)
        self.assertEqual(zeroconf_cls.return_value.close.call_count, 1)

    def test_close_without_publish_is_noop(self):
        print "test_close_without_publish_is_noop" #NOSONAR
        IbisDiscovery("door1", "10.0.0.1", 8080, ["PassengerCountingService"]).close()


if __name__ == "__main__":
    unittest.main()
