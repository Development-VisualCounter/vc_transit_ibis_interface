import unittest

from Protocol.consume.taskCis import CisConsumerTask, CisOperationError, REPLY_PATH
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


# Same layout as the bench's simulated CIS (VDV 301-2-3): line per stop, vehicle state in AllData.
_FULL = (
    '<CustomerInformationService.GetAllDataResponse><AllData>'
    '<TimeStamp><Value>2026-12-09T12:46:15+01:00</Value></TimeStamp>'
    '<VehicleRef><Value>MN1-101</Value></VehicleRef>'
    '<DefaultLanguage><Value>it</Value></DefaultLanguage>'
    '<TripInformation><TripRef><Value>L1-0815</Value></TripRef><StopSequence>'
    '<StopPoint><StopIndex><Value>1</Value></StopIndex><StopRef><Value>L1-PSC</Value></StopRef>'
    '<StopName><Value>Piscinola Scampia</Value><Language>it</Language></StopName>'
    '<DisplayContent><LineInformation><LineRef><Value>L1</Value></LineRef>'
    '<LineName><Value>Linea 1</Value><Language>it</Language></LineName><LineNumber><Value>1</Value></LineNumber>'
    '</LineInformation><Destination><DestinationRef><Value>L1-GAR</Value></DestinationRef>'
    '<DestinationName><Value>Garibaldi</Value><Language>it</Language></DestinationName></Destination>'
    '</DisplayContent></StopPoint>'
    '<StopPoint><StopIndex><Value>2</Value></StopIndex><StopRef><Value>L1-CHI</Value></StopRef>'
    '<StopName><Value>Chiaiano</Value><Language>it</Language></StopName>'
    '<DisplayContent><LineInformation><LineRef><Value>L1</Value></LineRef>'
    '<LineName><Value>Linea 1</Value><Language>it</Language></LineName><LineNumber><Value>1</Value></LineNumber>'
    '</LineInformation><Destination><DestinationRef><Value>L1-GAR</Value></DestinationRef>'
    '<DestinationName><Value>Garibaldi</Value><Language>it</Language></DestinationName></Destination>'
    '</DisplayContent></StopPoint>'
    '</StopSequence><LocationState>BetweenStop</LocationState><RouteDirection>Forward</RouteDirection>'
    '</TripInformation>'
    '<CurrentStopIndex><Value>1</Value></CurrentStopIndex>'
    '<RouteDeviation>onroute</RouteDeviation>'
    '<DoorState>AllDoorsClosed</DoorState>'
    '<VehicleStopRequested><Value>false</Value></VehicleStopRequested>'
    '<ExitSide>right</ExitSide>'
    '<MovingDirectionForward><Value>true</Value></MovingDirectionForward>'
    '<VehicleMode>metro</VehicleMode>'
    '</AllData></CustomerInformationService.GetAllDataResponse>'
)


class TestCisOperationalData(unittest.TestCase):
    print "TestCisOperationalData" #NOSONAR

    def test_parse_reads_vehicle_state(self):
        print "test_parse_reads_vehicle_state" #NOSONAR
        parsed = CisConsumerTask.parse(_FULL)
        self.assertEqual(
            [parsed[key] for key in ("location_state", "route_deviation", "door_state", "vehicle_stop_requested",
                                     "exit_side", "moving_direction_forward", "vehicle_mode")],
            ["BetweenStop", "onroute", "AllDoorsClosed", "false", "right", "true", "metro"])

    def test_parse_reads_stop_vehicle_trip_and_line(self):
        print "test_parse_reads_stop_vehicle_trip_and_line" #NOSONAR
        parsed = CisConsumerTask.parse(_FULL)
        self.assertEqual(
            [parsed[key] for key in ("stop_index", "stop_ref", "stop_name", "destination", "vehicle_id",
                                     "service_journey_id", "route_direction", "line_ref", "line_name",
                                     "line_number")],
            ["1", "L1-PSC", "Piscinola Scampia", "Garibaldi", "MN1-101", "L1-0815", "Forward", "L1",
             "Linea 1", "1"])

    def test_line_falls_back_to_trip_when_current_stop_unknown(self):
        print "test_line_falls_back_to_trip_when_current_stop_unknown" #NOSONAR
        parsed = CisConsumerTask.parse(_FULL.replace("<CurrentStopIndex><Value>1<", "<CurrentStopIndex><Value>9<"))
        self.assertIsNone(parsed["stop_ref"])
        self.assertEqual(parsed["line_ref"], "L1")

    def test_first_update_logs_every_group_with_values(self):
        print "test_first_update_logs_every_group_with_values" #NOSONAR
        lines = dict(CisConsumerTask.changes({}, CisConsumerTask.parse(_FULL)))
        self.assertEqual(sorted(lines.keys()), ["Destination", "Line", "Stop", "Trip", "Vehicle", "Vehicle state"])
        self.assertIn("DoorState=AllDoorsClosed", lines["Vehicle state"])
        self.assertIn("ExitSide=right", lines["Vehicle state"])
        self.assertEqual(lines["Vehicle"], "VehicleRef=MN1-101, DefaultLanguage=it")
        self.assertEqual(lines["Line"], "LineRef=L1, LineName=Linea 1, LineNumber=1")
        self.assertEqual(lines["Destination"], "DestinationRef=L1-GAR, DestinationName=Garibaldi")

    def test_door_change_logs_only_vehicle_state(self):
        print "test_door_change_logs_only_vehicle_state" #NOSONAR
        before = CisConsumerTask.parse(_FULL)
        after = CisConsumerTask.parse(_FULL.replace("AllDoorsClosed", "DoorsOpen")
                                      .replace("BetweenStop", "AtStop"))
        self.assertEqual(CisConsumerTask.changes(before, after),
                         [("Vehicle state", "LocationState=AtStop, DoorState=DoorsOpen")])

    def test_stop_change_logs_only_current_stop(self):
        print "test_stop_change_logs_only_current_stop" #NOSONAR
        before = CisConsumerTask.parse(_FULL)
        after = CisConsumerTask.parse(_FULL.replace("<CurrentStopIndex><Value>1<", "<CurrentStopIndex><Value>2<"))
        self.assertEqual(CisConsumerTask.changes(before, after),
                         [("Stop", "CurrentStopIndex=2, StopRef=L1-CHI, StopName=Chiaiano")])

    def test_vehicle_trip_and_line_changes_are_logged_apart(self):
        print "test_vehicle_trip_and_line_changes_are_logged_apart" #NOSONAR
        before = CisConsumerTask.parse(_FULL)
        after = CisConsumerTask.parse(_FULL.replace("MN1-101", "MN1-102").replace("L1-0815", "L1-0830")
                                      .replace("<LineNumber><Value>1<", "<LineNumber><Value>2<"))
        self.assertEqual(CisConsumerTask.changes(before, after), [
            ("Vehicle", "VehicleRef=MN1-102"),
            ("Trip", "TripRef=L1-0830"),
            ("Line", "LineNumber=2"),
        ])

    def test_same_data_logs_nothing(self):
        print "test_same_data_logs_nothing" #NOSONAR
        self.assertEqual(CisConsumerTask.changes(CisConsumerTask.parse(_FULL), CisConsumerTask.parse(_FULL)), [])

    def test_accented_names_are_logged(self):
        print "test_accented_names_are_logged" #NOSONAR
        body = _FULL.replace("Piscinola Scampia", "Universit\xc3\xa0")
        lines = dict(CisConsumerTask.changes({}, CisConsumerTask.parse(body)))
        self.assertIn("StopName=Universit", lines["Stop"])


# Every optional element of AllData (VDV 301-2-3 table 3, IBIS-IP common V2.2), two languages, two trips.
def _text(tag, *pairs):
    return "".join("<{0}><Value>{1}</Value><Language>{2}</Language></{0}>".format(tag, value, language)
                   for value, language in pairs)


def _value(tag, value):
    return "<{0}><Value>{1}</Value></{0}>".format(tag, value)


def _display_content(line_ref, line_name, destination_ref, destination, extra=""):
    return ('<LineInformation>' + _value("LineRef", line_ref) + _text("LineName", (line_name, "de")) +
            '</LineInformation><Destination>' + _value("DestinationRef", destination_ref) +
            _text("DestinationName", (destination, "de")) + '</Destination>' + extra)


_RICH = (
    '<CustomerInformationService.GetAllDataResponse><AllData>' +
    _value("TimeStamp", "2026-12-10T10:00:00+01:00") + _value("VehicleRef", "TW-7") +
    _value("DefaultLanguage", "de") +
    '<GlobalDisplayContent>' + _display_content("S", "Sonderfahrt", "DEP", "Betriebshof") + '</GlobalDisplayContent>'
    '<TripInformation>' + _value("TripRef", "T1") + '<StopSequence>'
    '<StopPoint>' + _value("StopIndex", "1") + _value("StopRef", "HBF") +
    _text("StopName", ("Main Station", "en"), ("Hauptbahnhof", "de")) +
    _text("StopAlternativeName", ("Hbf", "de")) + _value("Platform", "2") +
    '<DisplayContent>' + _value("DisplayContentRef", "DC1") +
    '<LineInformation>' + _value("LineRef", "L4") + _text("LineName", ("Linie 4", "de")) +
    _text("LineShortName", ("4", "de")) + _value("LineNumber", "4") + _value("LineCode", "404") +
    '</LineInformation><Destination>' + _value("DestinationRef", "ZOO") +
    _text("DestinationName", ("Zoo", "en"), ("Tiergarten", "de")) + _text("DestinationShortName", ("Zoo", "de")) +
    '</Destination>'
    '<ViaPoint>' + _value("ViaPointRef", "V1") + _text("PlaceName", ("Markt", "de")) + '</ViaPoint>'
    '<ViaPoint>' + _value("ViaPointRef", "V2") + '</ViaPoint>' +
    _text("AdditionalInformation", ("Delays expected", "en"), ("Verspaetungen moeglich", "de")) +
    _text("AdditionalInformation1", ("Barrierefrei", "de")) + _text("AdditionalInformation3", ("Letzte Fahrt", "de")) +
    _value("RunNumber", "12") +
    '</DisplayContent>'
    '<StopAnnouncement>' + _value("AnnouncementRef", "A1") + _text("AnnouncementText", ("Ausstieg links", "de")) +
    '</StopAnnouncement>' +
    _value("ArrivalScheduled", "2026-12-10T10:01:00+01:00") + _value("ArrivalExpected", "2026-12-10T10:01:20+01:00") +
    _value("DepartureScheduled", "2026-12-10T10:02:00+01:00") +
    _value("DepartureExpected", "2026-12-10T10:02:20+01:00") +
    _value("RecordedArrivalTime", "2026-12-10T10:01:30+01:00") + _value("DistanceToNextStop", "850") +
    '<Connection>' + _value("StopRef", "HBF-BUS") + _value("ConnectionRef", "C1") +
    '<ConnectionType>Interchange</ConnectionType>'
    '<DisplayContent>' + _display_content("B12", "Bus 12", "AIR", "Flughafen") + '</DisplayContent>' +
    _value("Platform", "B3") + '<ConnectionState>ConnectionOK</ConnectionState>'
    '<ConnectionMode><PtMainMode>BusSubmode</PtMainMode></ConnectionMode>' +
    _value("ExpectedDepartureTime", "2026-12-10T10:07:00+01:00") +
    '</Connection>' +
    _value("FareZone", "A") + _value("FareZone", "B") +
    '</StopPoint>'
    '<StopPoint>' + _value("StopIndex", "2") + _value("StopRef", "MKT") + _text("StopName", ("Markt", "de")) +
    '<DisplayContent>' + _display_content("L4", "Linie 4", "ZOO", "Tiergarten") + '</DisplayContent></StopPoint>'
    '</StopSequence>'
    '<LocationState>AtStop</LocationState>' + _value("TimetableDelay", "90") +
    _text("AdditionalTextMessage", ("Bitte zuruecktreten", "de")) +
    _text("AdditionalTextMessage1", ("Ersatzverkehr", "de")) +
    '<AdditionalAnnouncement>' + _value("AnnouncementRef", "AA1") +
    _text("AnnouncementText", ("Masken empfohlen", "de")) + '</AdditionalAnnouncement>'
    '<RouteDirection>Forward</RouteDirection>' +
    _value("RunNumber", "7") + _value("PatternNumber", "3") + _value("PathDestinationNumber", "41") +
    '</TripInformation>'
    '<TripInformation>' + _value("TripRef", "T2") + '<StopSequence>'
    '<StopPoint>' + _value("StopIndex", "3") + _value("StopRef", "NEXT") + _text("StopName", ("Naechster", "de")) +
    '<DisplayContent>' + _display_content("L9", "Linie 9", "END", "Endstation") + '</DisplayContent></StopPoint>'
    '</StopSequence></TripInformation>' +
    _value("CurrentStopIndex", "1") + '<RouteDeviation>onroute</RouteDeviation>'
    '<DoorState>AllDoorsClosed</DoorState>' + _value("InPanic", "false") +
    _value("VehicleStopRequested", "true") + '<ExitSide>left</ExitSide>' +
    _value("MovingDirectionForward", "true") + '<VehicleMode>tram</VehicleMode>'
    '<MyOwnVehicleMode><PtMainMode>TramSubmode</PtMainMode><TramSubmode>cityTram</TramSubmode></MyOwnVehicleMode>' +
    _value("SpeakerActive", "false") + _value("StopInformationActive", "true") +
    '<TripState>OnTrip</TripState>'
    '</AllData></CustomerInformationService.GetAllDataResponse>'
)


class TestCisStandardFields(unittest.TestCase):
    print "TestCisStandardFields" #NOSONAR

    def _parsed(self, body=_RICH):
        return CisConsumerTask.parse(body)

    def test_alldata_level_fields(self):
        print "test_alldata_level_fields" #NOSONAR
        parsed = self._parsed()
        self.assertEqual(
            [parsed[key] for key in ("timestamp", "vehicle_id", "default_language", "in_panic", "vehicle_mode",
                                     "my_own_vehicle_mode", "speaker_active", "stop_information_active",
                                     "trip_state")],
            ["2026-12-10T10:00:00+01:00", "TW-7", "de", "false", "tram", "TramSubmode/cityTram", "false", "true",
             "OnTrip"])

    def test_trip_fields_and_next_trip(self):
        print "test_trip_fields_and_next_trip" #NOSONAR
        parsed = self._parsed()
        self.assertEqual(
            [parsed[key] for key in ("service_journey_id", "location_state", "timetable_delay",
                                     "additional_text_message", "additional_announcement", "route_direction",
                                     "next_trip_ref")],
            ["T1", "AtStop", "90", "Bitte zuruecktreten", "Masken empfohlen", "Forward", "T2"])

    def test_stop_fields(self):
        print "test_stop_fields" #NOSONAR
        parsed = self._parsed()
        self.assertEqual(
            [parsed[key] for key in ("stop_index", "stop_ref", "stop_name", "stop_alternative_name", "platform",
                                     "stop_announcement", "arrival_scheduled", "departure_scheduled",
                                     "recorded_arrival_time", "distance_to_next_stop", "fare_zones")],
            ["1", "HBF", "Hauptbahnhof", "Hbf", "2", "Ausstieg links", "2026-12-10T10:01:00+01:00",
             "2026-12-10T10:02:00+01:00", "2026-12-10T10:01:30+01:00", "850", "A, B"])

    def test_display_content_fields(self):
        print "test_display_content_fields" #NOSONAR
        parsed = self._parsed()
        self.assertEqual(
            [parsed[key] for key in ("display_content_ref", "line_ref", "line_name", "line_short_name",
                                     "line_number", "line_code", "destination_ref", "destination",
                                     "destination_short_name", "via_points", "additional_information")],
            ["DC1", "L4", "Linie 4", "4", "4", "404", "ZOO", "Tiergarten", "Zoo", "Markt / V2",
             "Verspaetungen moeglich"])

    def test_connection_summary(self):
        print "test_connection_summary" #NOSONAR
        self.assertEqual(self._parsed()["connections"],
                         "Interchange BusSubmode Bus 12 -> Flughafen platform B3 at 2026-12-10T10:07:00+01:00 (ConnectionOK)")

    def test_connection_does_not_leak_into_stop(self):
        print "test_connection_does_not_leak_into_stop" #NOSONAR
        body = _RICH.replace(_value("Platform", "2"), "")
        self.assertIsNone(self._parsed(body)["platform"])

    def test_global_display_content(self):
        print "test_global_display_content" #NOSONAR
        parsed = self._parsed()
        self.assertEqual([parsed["global_line_ref"], parsed["global_line_name"], parsed["global_destination"]],
                         ["S", "Sonderfahrt", "Betriebshof"])

    def test_names_follow_default_language(self):
        print "test_names_follow_default_language" #NOSONAR
        parsed = self._parsed(_RICH.replace(_value("DefaultLanguage", "de"), _value("DefaultLanguage", "en")))
        self.assertEqual([parsed["stop_name"], parsed["destination"], parsed["additional_information"]],
                         ["Main Station", "Zoo", "Delays expected"])

    def test_missing_language_falls_back_to_first_text(self):
        print "test_missing_language_falls_back_to_first_text" #NOSONAR
        parsed = self._parsed(_RICH.replace(_value("DefaultLanguage", "de"), _value("DefaultLanguage", "fr")))
        self.assertEqual(parsed["stop_name"], "Main Station")

    def test_configured_language_wins_over_default_language(self):
        print "test_configured_language_wins_over_default_language" #NOSONAR
        parsed = CisConsumerTask.parse(_RICH, "en")
        self.assertEqual([parsed["stop_name"], parsed["destination"], parsed["default_language"]],
                         ["Main Station", "Zoo", "de"])

    def test_configured_language_not_sent_falls_back_to_first_text(self):
        print "test_configured_language_not_sent_falls_back_to_first_text" #NOSONAR
        self.assertEqual(CisConsumerTask.parse(_RICH, "it")["stop_name"], "Main Station")

    def test_current_stop_is_searched_in_current_trip_only(self):
        print "test_current_stop_is_searched_in_current_trip_only" #NOSONAR
        parsed = self._parsed(_RICH.replace(_value("CurrentStopIndex", "1"), _value("CurrentStopIndex", "3")))
        self.assertIsNone(parsed["stop_ref"])
        self.assertEqual(parsed["line_ref"], "L4")

    def test_line_fallback_ignores_global_display_content(self):
        print "test_line_fallback_ignores_global_display_content" #NOSONAR
        parsed = self._parsed(_RICH.replace(_value("CurrentStopIndex", "1"), _value("CurrentStopIndex", "7")))
        self.assertEqual([parsed["line_ref"], parsed["line_name"]], ["L4", "Linie 4"])

    def test_vehicle_mode_only_in_netex_form(self):
        print "test_vehicle_mode_only_in_netex_form" #NOSONAR
        parsed = self._parsed(_RICH.replace("<VehicleMode>tram</VehicleMode>", ""))
        self.assertIsNone(parsed["vehicle_mode"])
        self.assertEqual(parsed["my_own_vehicle_mode"], "TramSubmode/cityTram")

    def test_trip_state_change_is_logged(self):
        print "test_trip_state_change_is_logged" #NOSONAR
        before = self._parsed()
        after = self._parsed(_RICH.replace("<TripState>OnTrip<", "<TripState>OffTrip<")
                             .replace("2026-12-10T10:00:00", "2026-12-10T10:00:05"))
        self.assertEqual(CisConsumerTask.changes(before, after), [("Vehicle state", "TripState=OffTrip")])

    def test_operation_error_instead_of_data(self):
        print "test_operation_error_instead_of_data" #NOSONAR
        body = ('<CustomerInformationService.GetAllDataResponse>' + _value("OperationErrorMessage", "no trip") +
                '</CustomerInformationService.GetAllDataResponse>')
        with self.assertRaises(CisOperationError):
            CisConsumerTask.parse(body)
        task = CisConsumerTask(reply_host="192.168.4.55", reply_port=8080)
        task.on_notification(_RICH)
        root = ibisXml.parse_request(task.on_notification(body))
        self.assertEqual(ibisXml.scalar(root, "DataAccepted"), "false")
        self.assertEqual(task.context()["stop_ref"], "HBF")

    def test_v2_3_fields(self):
        print "test_v2_3_fields" #NOSONAR
        parsed = self._parsed()
        self.assertEqual(
            [parsed[key] for key in ("arrival_expected", "departure_expected", "additional_information_n",
                                     "display_run_number", "additional_text_message_n", "run_number",
                                     "pattern_number", "path_destination_number")],
            ["2026-12-10T10:01:20+01:00", "2026-12-10T10:02:20+01:00", "1: Barrierefrei | 3: Letzte Fahrt", "12",
             "1: Ersatzverkehr", "7", "3", "41"])

    def test_v2_2_message_without_v2_3_fields(self):
        print "test_v2_2_message_without_v2_3_fields" #NOSONAR
        parsed = self._parsed(_FULL)
        self.assertEqual([parsed["stop_ref"], parsed["run_number"], parsed["arrival_expected"],
                          parsed["additional_information_n"]], ["L1-PSC", None, None, None])

    def test_configured_version_2_2_leaves_2_3_fields_empty(self):
        print "test_configured_version_2_2_leaves_2_3_fields_empty" #NOSONAR
        parsed = CisConsumerTask.parse(_RICH, None, "2.2")
        self.assertEqual([parsed[key] for key in ("arrival_expected", "run_number", "additional_information_n")],
                         [None, None, None])
        self.assertEqual([parsed["line_code"], parsed["trip_state"], parsed["arrival_scheduled"]],
                         ["404", "OnTrip", "2026-12-10T10:01:00+01:00"])

    def test_configured_version_2_0_leaves_2_2_fields_empty(self):
        print "test_configured_version_2_0_leaves_2_2_fields_empty" #NOSONAR
        parsed = CisConsumerTask.parse(_RICH, None, "2.0")
        self.assertEqual([parsed[key] for key in ("line_code", "trip_state", "my_own_vehicle_mode", "run_number")],
                         [None, None, None, None])
        # ConnectionMode is from 2.2: without TransportMode, no mode is shown.
        self.assertEqual(parsed["connections"],
                         "Interchange Bus 12 -> Flughafen platform B3 at 2026-12-10T10:07:00+01:00 (ConnectionOK)")

    def test_display_content_choice_follows_the_version(self):
        print "test_display_content_choice_follows_the_version" #NOSONAR
        second = '<DisplayContent>' + _display_content("L5", "Linie 5", "UNI", "Universitaet") + '</DisplayContent>'
        body = _RICH.replace('<StopAnnouncement>' + _value("AnnouncementRef", "A1"),
                             second + '<StopAnnouncement>' + _value("AnnouncementRef", "A1"))
        # 2.2 on: the one without DisplayContentRef; before: the first one.
        self.assertEqual(CisConsumerTask.parse(body)["line_ref"], "L5")
        self.assertEqual(CisConsumerTask.parse(body, None, "2.0")["line_ref"], "L4")

    def test_escaped_inline_formatting_is_removed(self):
        print "test_escaped_inline_formatting_is_removed" #NOSONAR
        body = _RICH.replace("<Value>Hauptbahnhof</Value>",
                             '<Value>Hauptbahnhof &lt;icon type="P+R"&gt;[P+R]&lt;/icon&gt;</Value>')
        self.assertEqual(self._parsed(body)["stop_name"], "Hauptbahnhof [P+R]")

    def test_inline_formatting_elements_keep_their_content(self):
        print "test_inline_formatting_elements_keep_their_content" #NOSONAR
        body = _RICH.replace("<Value>Tiergarten</Value>", "<Value>Tier<b>garten</b> Ost<br/></Value>", 1)
        self.assertEqual(self._parsed(body)["destination"], "Tiergarten Ost")

    def test_display_content_without_ref_is_preferred(self):
        print "test_display_content_without_ref_is_preferred" #NOSONAR
        generic = ('<DisplayContent>' + _display_content("L4X", "Linie 4 Express", "ZOO", "Zoo Express") +
                   '</DisplayContent>')
        body = _RICH.replace('<StopAnnouncement>', generic + '<StopAnnouncement>', 1)
        parsed = self._parsed(body)
        self.assertEqual([parsed["display_content_ref"], parsed["line_ref"], parsed["destination"]],
                         [None, "L4X", "Zoo Express"])

    def test_v2_3_fields_are_logged(self):
        print "test_v2_3_fields_are_logged" #NOSONAR
        lines = dict(CisConsumerTask.changes({}, self._parsed()))
        self.assertIn("ArrivalExpected=2026-12-10T10:01:20+01:00", lines["Stop"])
        self.assertIn("AdditionalInformation(n)=1: Barrierefrei | 3: Letzte Fahrt", lines["Destination"])
        self.assertIn("RunNumber=7, PatternNumber=3, PathDestinationNumber=41", lines["Trip"])

    def test_subscription_response_heartbeat_and_error(self):
        print "test_subscription_response_heartbeat_and_error" #NOSONAR
        accepted = ('<X.SubscribeAllDataResponse>' + _value("Active", "true") + _value("Heartbeat", "PT60S") +
                    '</X.SubscribeAllDataResponse>')
        refused = ('<X.SubscribeAllDataResponse>' + _value("Active", "false") +
                   _value("OperationErrorMessage", "busy") + '</X.SubscribeAllDataResponse>')
        self.assertEqual(CisConsumerTask.subscription_response(accepted), (True, "PT60S", None))
        self.assertEqual(CisConsumerTask.subscription_response(refused), (False, None, "busy"))


class _Dispatcher(object):
    def __init__(self):
        self.routes = {}
        self.quiet = {}

    def register(self, method, path, handler, quiet=False):
        self.routes[(method, path)] = handler
        self.quiet[(method, path)] = quiet


class TestCisSubscriptionMessages(unittest.TestCase):
    print "TestCisSubscriptionMessages" #NOSONAR

    def test_subscribe_request_has_reply_address(self):
        print "test_subscribe_request_has_reply_address" #NOSONAR
        root = ibisXml.parse_request(CisConsumerTask.subscribe_request("SubscribeAllData", "192.168.4.55", 8080))
        self.assertEqual(ibisXml.operation_name(root), "CustomerInformationService.SubscribeAllDataRequest")
        self.assertEqual(ibisXml.scalar(root, "Client-IP-Address"), "192.168.4.55")
        self.assertEqual(ibisXml.scalar(root, "ReplyPort"), "8080")
        self.assertEqual(ibisXml.scalar(root, "ReplyPath"), REPLY_PATH)

    def test_subscription_active_reads_value(self):
        print "test_subscription_active_reads_value" #NOSONAR
        body = '<X.SubscribeAllDataResponse><Active><Value>{}</Value></Active></X.SubscribeAllDataResponse>'
        self.assertTrue(CisConsumerTask.subscription_active(body.format("true")))
        self.assertFalse(CisConsumerTask.subscription_active(body.format("false")))
        self.assertFalse(CisConsumerTask.subscription_active("<X.SubscribeAllDataResponse/>"))

    def test_register_adds_notification_route(self):
        print "test_register_adds_notification_route" #NOSONAR
        task = CisConsumerTask(reply_host="192.168.4.55", reply_port=8080)
        dispatcher = _Dispatcher()
        task.register(dispatcher)
        self.assertEqual(list(dispatcher.routes.keys()), [("POST", REPLY_PATH)])
        self.assertTrue(dispatcher.quiet[("POST", REPLY_PATH)])

    def test_notification_updates_context_and_accepts(self):
        print "test_notification_updates_context_and_accepts" #NOSONAR
        task = CisConsumerTask(reply_host="192.168.4.55", reply_port=8080)
        root = ibisXml.parse_request(task.on_notification(_SAMPLE))
        self.assertEqual(ibisXml.scalar(root, "DataAccepted"), "true")
        self.assertEqual(task.context()["stop_ref"], "17144")
        self.assertEqual(task.context()["vehicle_id"], "244")

    def test_invalid_notification_is_rejected_and_keeps_context(self):
        print "test_invalid_notification_is_rejected_and_keeps_context" #NOSONAR
        task = CisConsumerTask(reply_host="192.168.4.55", reply_port=8080)
        task.on_notification(_SAMPLE)
        root = ibisXml.parse_request(task.on_notification("<broken"))
        self.assertEqual(ibisXml.scalar(root, "DataAccepted"), "false")
        self.assertEqual(task.context()["stop_ref"], "17144")


if __name__ == "__main__":
    unittest.main()
