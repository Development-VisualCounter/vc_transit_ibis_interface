import unittest
from collections import OrderedDict
from xml.etree import ElementTree as ET

from Protocol import vdvVersions
from Protocol.publish.passengerCountingService import (
    PassengerCountingService, APPROACH_CUMULATIVE, APPROACH_PER_STOP_RESET, CORE_CLASS_MAP,
    class_map_from_config, counts_by_class)
from Protocol.publish.taskIbisServer import service_versions

_COUNTS = {
    "Adult In": 12, "Adult Out": 8, "Kid In": 4, "Kid Out": 2, "WheelChair In": 1, "WheelChair Out": 0,
    "BabyBuggy In": 2, "BabyBuggy Out": 1, "Bicycle In": 3, "Bicycle Out": 1, "Unknown In": 8, "Unknown Out": 8,
}


class _Core(object):
    def counts_dict(self):
        return _COUNTS

    def read_door_state(self):
        return "Closed"

    def core_is_stopped(self):
        return False


def _sent_classes(xml):
    result = OrderedDict()
    for count in ET.fromstring(xml).iter():
        if count.tag.split("}")[-1] != "Count":
            continue
        values = dict((child.tag.split("}")[-1], child) for child in count)
        result[values["ObjectClass"].text] = (values["In"][0].text, values["Out"][0].text)
    return result


class _Dispatcher(object):
    def __init__(self):
        self.paths = []

    def register(self, method, path, handler):
        self.paths.append(path)


class _Tracker(object):
    pass


class TestServiceVersions(unittest.TestCase):

    def test_defaults(self):
        self.assertEqual([("PassengerCountingService", "2.1"), ("DeviceManagementService", "2.2")],
                         service_versions({}))
        self.assertEqual("2.3", vdvVersions.cis_version({}))

    def test_version_per_service(self):
        config = {"vdv": {"pcs_version": "1.0", "dms_version": "2.4"}, "cis": {"version": "2.2"}}
        self.assertEqual([("PassengerCountingService", "1.0"), ("DeviceManagementService", "2.4")],
                         service_versions(config))
        self.assertEqual("2.2", vdvVersions.cis_version(config))

    def test_old_vdv_version_still_sets_the_pcs_version(self):
        self.assertEqual("1.0", vdvVersions.pcs_version({"vdv_version": "1.0"}))
        self.assertEqual("2.1", vdvVersions.pcs_version({"vdv_version": "2.1", "vdv": {"pcs_version": ""}}))

    def test_unknown_version_falls_back_to_the_default(self):
        self.assertEqual("2.1", vdvVersions.pcs_version({"vdv": {"pcs_version": "9.9"}}))
        self.assertEqual("2.2", vdvVersions.dms_version({"vdv": {"dms_version": "2.1"}}))

    def test_at_least(self):
        self.assertTrue(vdvVersions.at_least("2.10", "2.2"))
        self.assertFalse(vdvVersions.at_least("2.0", "2.2"))

    def _registered(self, counting_state_operations):
        dispatcher = _Dispatcher()
        PassengerCountingService("1", _Core(), lambda: "", counting_state_tracker=_Tracker(),
                                 counting_state_operations=counting_state_operations).register(dispatcher)
        return dispatcher.paths

    def test_pcs_1_0_has_no_counting_state_operations(self):
        self.assertIn("/PassengerCountingService/GetCountingState", self._registered(True))
        self.assertNotIn("/PassengerCountingService/GetCountingState", self._registered(False))


class TestObjectClassMap(unittest.TestCase):

    def test_missing_or_empty_config_is_the_default(self):
        self.assertEqual(CORE_CLASS_MAP, class_map_from_config(None))
        self.assertEqual(CORE_CLASS_MAP, class_map_from_config([]))

    def test_list_follows_vdv_order(self):
        self.assertEqual([("Adult", ("Adult", "Unknown")), ("Child", ("Kid",))],
                         class_map_from_config(["Child", "Adult"]))

    def test_classes_not_offered_are_left_out(self):
        self.assertEqual([("Adult", ("Adult", "Unknown"))], class_map_from_config(["Adult", "Unidentified", "Other"]))
        self.assertEqual(CORE_CLASS_MAP, class_map_from_config(["Other"]))

    def test_first_form_of_the_setting_uses_its_classes(self):
        self.assertEqual(class_map_from_config(["Adult", "Child"]),
                         class_map_from_config({"Adult": ["Adult", "Unknown"], "Child": ["Kid"]}))

    def test_default_adds_unknown_to_adult(self):
        self.assertEqual((20, 16), counts_by_class(_COUNTS)["Adult"])

    def test_get_all_data_sends_only_ticked_classes(self):
        service = PassengerCountingService("1", _Core(), lambda: "2026-12-11T10:00:00+01:00",
                                           counting_approach=APPROACH_CUMULATIVE,
                                           class_map=class_map_from_config(["Adult", "Child"]))
        self.assertEqual(OrderedDict([("Adult", ("20", "16")), ("Child", ("4", "2"))]),
                         _sent_classes(service.get_all_data()))

    def test_get_all_data_default_classes(self):
        service = PassengerCountingService("1", _Core(), lambda: "2026-12-11T10:00:00+01:00",
                                           counting_approach=APPROACH_CUMULATIVE)
        self.assertEqual(["Adult", "Child", "Bike", "WheelChair", "Pram"], list(_sent_classes(service.get_all_data())))


class _StartCore(_Core):
    def __init__(self):
        self.calls = []

    def start_counting(self):
        self.calls.append("start_counting")
        return True

    def start_count(self):
        self.calls.append("start_count")
        return True


class TestStartCountingApproach(unittest.TestCase):

    def _start(self, approach):
        core = _StartCore()
        PassengerCountingService("1", core, lambda: "", counting_approach=approach).start_counting("")
        return core.calls

    def test_cumulative_does_not_reset_the_counts(self):
        self.assertEqual(["start_count"], self._start(APPROACH_CUMULATIVE))

    def test_per_stop_reset_starts_from_zero(self):
        self.assertEqual(["start_counting"], self._start(APPROACH_PER_STOP_RESET))


if __name__ == "__main__":
    unittest.main()
