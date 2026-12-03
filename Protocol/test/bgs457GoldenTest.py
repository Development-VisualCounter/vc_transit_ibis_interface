import os
import unittest
from xml.etree import ElementTree as ET

from Protocol.publish.taskIbisServer import IbisServerTask

_FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "example_apc_control_unit_vdv457.xml")

_JOURNEY = {
    "service_journey_id": "S1_01",
    "destination": "Minden",
    "departure_time": "2024-07-08T08:00:00",
    "destination_time": "2024-07-08T09:00:00",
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
    "WheelChair In": 0, "WheelChair Out": 0,
    "Bicycle In": 2, "Bicycle Out": 1,
}


def _local(tag):
    return tag.split("}")[-1]


def _normalize(element):
    text = (element.text or "").strip() or None
    return (_local(element.tag), text, [_normalize(child) for child in element])


def _first(root, localname):
    for element in root.iter():
        if _local(element.tag) == localname:
            return element
    return None


def _value(root, localname):
    node = _first(root, localname)
    if node is None:
        return None
    value = node.find("Value")
    return value.text if value is not None else node.text


class TestBgs457MatchesClientExample(unittest.TestCase):
    print "TestBgs457MatchesClientExample" #NOSONAR

    @classmethod
    def setUpClass(cls):
        with open(_FIXTURE) as handle:
            cls.example = ET.fromstring(handle.read())
        cls.ours = ET.fromstring(
            IbisServerTask.build_get_all_data(_JOURNEY, _STOP, "1L", _COUNTS, "SingleDoorOpen", 1))

    def test_counting_block_matches_first_door(self):
        print "test_counting_block_matches_first_door" #NOSONAR
        self.assertEqual(_normalize(_first(self.ours, "Counting")),
                         _normalize(_first(self.example, "Counting")))

    def test_header_values_match_example(self):
        print "test_header_values_match_example" #NOSONAR
        for tag in ("ServiceJourneyID", "DataType", "Destination", "VehicleID",
                    "TypeOfSurvey", "StopStatus", "StopRef", "AreaID", "SequentialNumber"):
            self.assertEqual(_value(self.ours, tag), _value(self.example, tag),
                             msg="mismatch on {}".format(tag))

    def test_query_type_attribute_matches(self):
        print "test_query_type_attribute_matches" #NOSONAR
        self.assertEqual(_first(self.ours, "HeaderCounting").get("QueryType"),
                         _first(self.example, "HeaderCounting").get("QueryType"))

    def test_root_tag_matches_example(self):
        print "test_root_tag_matches_example" #NOSONAR
        self.assertEqual(self.ours.tag, self.example.tag)


if __name__ == "__main__":
    unittest.main()
