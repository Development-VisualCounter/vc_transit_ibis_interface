import unittest

from Protocol.consume.taskCis import CisConsumerTask
from Protocol.publish.taskIbisServer import IbisServerTask
from Utils import ibisXml

_SAMPLE = (
    '<CustomerInformationService.GetAllDataResponse>'
    '<AllData>'
    '<TimeStamp><Value>2024-01-23T09:20:00</Value></TimeStamp>'
    '<VehicleRef><Value>244</Value></VehicleRef>'
    '<TripInformation>'
    '<TripRef><Value>7</Value></TripRef>'
    '<StopSequence>'
    '<StopPoint><StopIndex><Value>1</Value></StopIndex><StopRef><Value>1033</Value></StopRef>'
    '<DisplayContent><Destination><DestinationRef><Value>35</Value></DestinationRef>'
    '<DestinationName><Value>Kohlscheid</Value><Language>de</Language></DestinationName></Destination></DisplayContent>'
    '</StopPoint>'
    '<StopPoint><StopIndex><Value>2</Value></StopIndex><StopRef><Value>17144</Value></StopRef>'
    '<DisplayContent><Destination><DestinationRef><Value>35</Value></DestinationRef>'
    '<DestinationName><Value>Goethestrasse</Value><Language>de</Language></DestinationName></Destination></DisplayContent>'
    '</StopPoint>'
    '</StopSequence>'
    '</TripInformation>'
    '<CurrentStopIndex><Value>2</Value></CurrentStopIndex>'
    '</AllData>'
    '</CustomerInformationService.GetAllDataResponse>'
)


class TestCisMethods(unittest.TestCase):
    print "TestCisMethods" #NOSONAR

    def test_vehicle_id(self):
        print "test_vehicle_id" #NOSONAR
        self.assertEqual(CisConsumerTask.parse(_SAMPLE)["vehicle_id"], "244")

    def test_service_journey_id_from_trip_ref(self):
        print "test_service_journey_id_from_trip_ref" #NOSONAR
        self.assertEqual(CisConsumerTask.parse(_SAMPLE)["service_journey_id"], "7")

    def test_current_stop_ref(self):
        print "test_current_stop_ref" #NOSONAR
        self.assertEqual(CisConsumerTask.parse(_SAMPLE)["stop_ref"], "17144")

    def test_current_stop_destination(self):
        print "test_current_stop_destination" #NOSONAR
        self.assertEqual(CisConsumerTask.parse(_SAMPLE)["destination"], "Goethestrasse")

    def test_to_journey(self):
        print "test_to_journey" #NOSONAR
        journey = IbisServerTask.to_journey(CisConsumerTask.parse(_SAMPLE))
        self.assertEqual(journey["vehicle_id"], "244")
        self.assertEqual(journey["destination"], "Goethestrasse")
        self.assertEqual(journey["service_journey_id"], "7")

    def test_to_stop(self):
        print "test_to_stop" #NOSONAR
        stop = IbisServerTask.to_stop(CisConsumerTask.parse(_SAMPLE), "2026-06-03T09:03:05+02:00")
        self.assertEqual(stop["stop_ref"], "17144")
        self.assertEqual(stop["timestamp_start"], "2026-06-03T09:03:05+02:00")

    def test_handles_default_namespace(self):
        print "test_handles_default_namespace" #NOSONAR
        namespaced = _SAMPLE.replace(
            "<CustomerInformationService.GetAllDataResponse>",
            '<CustomerInformationService.GetAllDataResponse xmlns="http://www.w3.org/2001/XMLSchema">')
        self.assertEqual(CisConsumerTask.parse(namespaced)["stop_ref"], "17144")

    def test_empty_on_missing_alldata(self):
        print "test_empty_on_missing_alldata" #NOSONAR
        self.assertEqual(CisConsumerTask.parse("<CustomerInformationService.GetAllDataResponse/>"), {})

    def test_current_stop_not_found_returns_none(self):
        print "test_current_stop_not_found_returns_none" #NOSONAR
        body = ('<CustomerInformationService.GetAllDataResponse><AllData>'
                '<VehicleRef><Value>244</Value></VehicleRef>'
                '<TripInformation><StopSequence>'
                '<StopPoint><StopIndex><Value>1</Value></StopIndex><StopRef><Value>1033</Value></StopRef></StopPoint>'
                '</StopSequence></TripInformation>'
                '<CurrentStopIndex><Value>99</Value></CurrentStopIndex>'
                '</AllData></CustomerInformationService.GetAllDataResponse>')
        result = CisConsumerTask.parse(body)
        self.assertIsNone(result["stop_ref"])
        self.assertIsNone(result["destination"])

    def test_find_returns_none_for_missing_element(self):
        print "test_find_returns_none_for_missing_element" #NOSONAR
        self.assertIsNone(ibisXml.find(None, "Anything"))

    def test_current_stop_without_destination(self):
        print "test_current_stop_without_destination" #NOSONAR
        body = ('<CustomerInformationService.GetAllDataResponse><AllData>'
                '<TripInformation><StopSequence>'
                '<StopPoint><StopIndex><Value>1</Value></StopIndex><StopRef><Value>1033</Value></StopRef></StopPoint>'
                '</StopSequence></TripInformation>'
                '<CurrentStopIndex><Value>1</Value></CurrentStopIndex>'
                '</AllData></CustomerInformationService.GetAllDataResponse>')
        result = CisConsumerTask.parse(body)
        self.assertEqual(result["stop_ref"], "1033")
        self.assertIsNone(result["destination"])


if __name__ == "__main__":
    unittest.main()
