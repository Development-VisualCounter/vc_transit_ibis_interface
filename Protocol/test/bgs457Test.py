import unittest
from xml.etree import ElementTree as ET

from Protocol.publish.taskIbisServer import IbisServerTask

_JOURNEY = {
    "service_journey_id": "S1_01",
    "departure_time": "2024-07-08T08:00:00",
    "destination_time": "2024-07-08T09:00:00",
    "destination": "Minden",
    "vehicle_id": "M-TR1234",
}
_STOP = {
    "stop_ref": "MD_1001",
    "timestamp_start": "2024-07-08T08:10:00",
    "timestamp_end": "2024-07-08T08:12:00",
}
_COUNTS = {
    "Adult In": 12, "Adult Out": 8,
    "Kid In": 4, "Kid Out": 2,
    "BabyBuggy In": 1, "BabyBuggy Out": 0,
    "WheelChair In": 0, "WheelChair Out": 1,
    "Bicycle In": 2, "Bicycle Out": 1,
}


def _value_of(root, localname):
    for element in root.iter():
        if element.tag.split("}")[-1] == localname:
            value = element.find("Value")
            return value.text if value is not None else element.text
    return None


def _build_root(open_state="SingleDoorOpen"):
    return ET.fromstring(IbisServerTask.build_get_all_data(_JOURNEY, _STOP, "1L", _COUNTS, open_state))


class TestBgs457Methods(unittest.TestCase):
    print "TestBgs457Methods" #NOSONAR

    def test_root_tag(self):
        print "test_root_tag" #NOSONAR
        self.assertEqual(_build_root().tag, IbisServerTask.BGS_ROOT)

    def test_no_default_namespace_so_control_unit_can_parse(self):
        print "test_no_default_namespace_so_control_unit_can_parse" #NOSONAR
        root = _build_root()
        self.assertIsNotNone(root.find("PassengerCountingServiceJourney"))

    def test_header_journey_fields(self):
        print "test_header_journey_fields" #NOSONAR
        root = _build_root()
        self.assertEqual(_value_of(root, "ServiceJourneyID"), "S1_01")
        self.assertEqual(_value_of(root, "Destination"), "Minden")
        self.assertEqual(_value_of(root, "VehicleID"), "M-TR1234")

    def test_stop_ref_is_value_wrapped(self):
        print "test_stop_ref_is_value_wrapped" #NOSONAR
        self.assertEqual(_value_of(_build_root(), "StopRef"), "MD_1001")

    def test_door_id(self):
        print "test_door_id" #NOSONAR
        self.assertEqual(_value_of(_build_root(), "DoorID"), "1L")

    def test_object_classes_and_mapping(self):
        print "test_object_classes_and_mapping" #NOSONAR
        root = _build_root()
        classes = {}
        for count in root.iter():
            if count.tag.split("}")[-1] != "Count":
                continue
            object_class = None
            in_value = None
            for child in count:
                name = child.tag.split("}")[-1]
                if name == "ObjectClass":
                    object_class = child.text
                elif name == "In":
                    in_value = child.find("Value").text
            classes[object_class] = in_value
        self.assertEqual(sorted(classes.keys()), ["Adult", "Child"])
        self.assertEqual(classes["Adult"], "12")
        self.assertEqual(classes["Child"], "4")

    def test_open_state_is_passed_through(self):
        print "test_open_state_is_passed_through" #NOSONAR
        self.assertEqual(_value_of(_build_root("SingleDoorClosed"), "OpenState"), "SingleDoorClosed")

    def test_sequential_number_is_rendered(self):
        print "test_sequential_number_is_rendered" #NOSONAR
        root = ET.fromstring(IbisServerTask.build_get_all_data(_JOURNEY, _STOP, "1L", _COUNTS, "SingleDoorOpen", 7))
        self.assertEqual(_value_of(root, "SequentialNumber"), "7")

    def test_header_counting_query_type(self):
        print "test_header_counting_query_type" #NOSONAR
        header = None
        for element in _build_root().iter():
            if element.tag.split("}")[-1] == "HeaderCounting":
                header = element
        self.assertEqual(header.get("QueryType"), "at stop")


if __name__ == "__main__":
    unittest.main()
