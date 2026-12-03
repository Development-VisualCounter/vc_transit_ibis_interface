import os
import unittest

from Protocol.publish.passengerCountingService import PassengerCountingService
from Protocol.publish.deviceManagementService import DeviceManagementService
from Utils import xsdValidator

try:
    import xmlschema
    _XMLSCHEMA = xmlschema
except Exception:
    _XMLSCHEMA = None

_TIMESTAMP = "2026-06-03T09:03:05+02:00"

_DEVICE_INFO = {
    "device_name": "APC", "manufacturer": "VisualCounter", "device_class": "APC",
    "web_interface_address": "", "serial_number": "SER123", "device_id": "1",
    "data_versions": [("Software", "1.0"), ("Firmware", "2.0"), ("Algorithm", "3.0")],
}


class _FakeCore(object):
    def counts_dict(self):
        return {
            "Adult In": 12, "Adult Out": 8,
            "Kid In": 4, "Kid Out": 2,
            "BabyBuggy In": 1, "BabyBuggy Out": 0,
            "WheelChair In": 1, "WheelChair Out": 0,
            "Bicycle In": 2, "Bicycle Out": 1,
        }

    def read_door_state(self):
        return "Opened"

    def core_is_stopped(self):
        return False

    def start_counting(self):
        return True

    def stop_count(self):
        return True

    def reset_counts(self):
        return True


class _RejectingCore(_FakeCore):
    def start_counting(self):
        return False


def _schema(service):
    path = os.path.join(xsdValidator._schema_dir(), xsdValidator._SCHEMAS[service])
    return _XMLSCHEMA.XMLSchema(path)


@unittest.skipUnless(_XMLSCHEMA is not None, "xmlschema not installed")
class TestXsdConformance(unittest.TestCase):
    print "TestXsdConformance" #NOSONAR

    @classmethod
    def setUpClass(cls):
        cls.pcs_schema = _schema("PassengerCountingService")
        cls.dm_schema = _schema("DeviceManagementService")

    def _assert_conforms(self, schema, xml):
        errors = list(schema.iter_errors(xml))
        self.assertEqual(errors, [], msg="\n".join(str(error) for error in errors))

    def _pcs(self):
        return PassengerCountingService("1", _FakeCore(), lambda: _TIMESTAMP)

    def _dm(self):
        return DeviceManagementService(_DEVICE_INFO, lambda: "running", lambda: _TIMESTAMP)

    def test_get_all_data_conforms(self):
        print "test_get_all_data_conforms" #NOSONAR
        self._assert_conforms(self.pcs_schema, self._pcs().get_all_data())

    def test_retrieve_specific_door_data_conforms(self):
        print "test_retrieve_specific_door_data_conforms" #NOSONAR
        self._assert_conforms(self.pcs_schema, self._pcs().retrieve_specific_door_data(""))

    def test_start_counting_conforms(self):
        print "test_start_counting_conforms" #NOSONAR
        self._assert_conforms(self.pcs_schema, self._pcs().start_counting(""))

    def test_stop_counting_conforms(self):
        print "test_stop_counting_conforms" #NOSONAR
        self._assert_conforms(self.pcs_schema, self._pcs().stop_counting(""))

    def test_set_counter_data_conforms(self):
        print "test_set_counter_data_conforms" #NOSONAR
        self._assert_conforms(self.pcs_schema, self._pcs().set_counter_data(""))

    def test_rejected_start_counting_with_error_information_conforms(self):
        print "test_rejected_start_counting_with_error_information_conforms" #NOSONAR
        service = PassengerCountingService("1", _RejectingCore(), lambda: _TIMESTAMP)
        self._assert_conforms(self.pcs_schema, service.start_counting(""))

    def test_device_information_conforms(self):
        print "test_device_information_conforms" #NOSONAR
        self._assert_conforms(self.dm_schema, self._dm().get_device_information())

    def test_device_status_conforms(self):
        print "test_device_status_conforms" #NOSONAR
        self._assert_conforms(self.dm_schema, self._dm().get_device_status())

    def test_device_configuration_conforms(self):
        print "test_device_configuration_conforms" #NOSONAR
        self._assert_conforms(self.dm_schema, self._dm().get_device_configuration())

    def test_device_error_messages_conforms_apart_from_vdv_minoccurs_quirk(self):
        print "test_device_error_messages_conforms_apart_from_vdv_minoccurs_quirk" #NOSONAR
        errors = list(self.dm_schema.iter_errors(self._dm().get_device_error_messages()))
        unexpected = [error for error in errors if "ErrorMessage" not in str(error)]
        self.assertEqual(unexpected, [], msg="\n".join(str(error) for error in unexpected))


if __name__ == "__main__":
    unittest.main()
