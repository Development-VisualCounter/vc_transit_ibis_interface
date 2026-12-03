import unittest
from datetime import datetime
from xml.etree import ElementTree as ET

from Utils import ibisXml


def _find_local(root, localname):
    for element in root.iter():
        if element.tag.split("}")[-1] == localname:
            return element
    return None


class TestIbisXmlMethods(unittest.TestCase):
    print "TestIbisXmlMethods" #NOSONAR

    def test_value_element(self):
        print "test_value_element" #NOSONAR
        element = ibisXml.value_element("DoorID", "1")
        self.assertEqual(element.tag, "DoorID")
        self.assertEqual(element.find("Value").text, "1")

    def test_value_element_accepts_int(self):
        print "test_value_element_accepts_int" #NOSONAR
        element = ibisXml.value_element("In", 7)
        self.assertEqual(element.find("Value").text, "7")

    def test_text_element_is_plain(self):
        print "test_text_element_is_plain" #NOSONAR
        element = ibisXml.text_element("DeviceState", "running")
        self.assertEqual(element.tag, "DeviceState")
        self.assertEqual(element.text, "running")
        self.assertEqual(len(list(element)), 0)

    def test_format_datetime_positive_offset(self):
        print "test_format_datetime_positive_offset" #NOSONAR
        moment = datetime(2026, 6, 3, 9, 3, 5)
        self.assertEqual(ibisXml.format_datetime(moment, 7200), "2026-06-03T09:03:05+02:00")

    def test_format_datetime_negative_offset(self):
        print "test_format_datetime_negative_offset" #NOSONAR
        moment = datetime(2026, 1, 1, 0, 0, 0)
        self.assertEqual(ibisXml.format_datetime(moment, -3600), "2026-01-01T00:00:00-01:00")

    def test_response_root_namespace(self):
        print "test_response_root_namespace" #NOSONAR
        root = ibisXml.response_root("PassengerCountingService.GetAllDataResponse")
        self.assertIsNone(root.get("xmlns"))
        self.assertEqual(root.get("xmlns:xsi"), ibisXml.XSI_NS)

    def test_to_bytes_has_declaration_and_root(self):
        print "test_to_bytes_has_declaration_and_root" #NOSONAR
        root = ibisXml.response_root("PassengerCountingService.GetAllDataResponse")
        data = ibisXml.to_bytes(root)
        self.assertIn("<?xml", data)
        self.assertIn("PassengerCountingService.GetAllDataResponse", data)

    def test_data_accepted_response(self):
        print "test_data_accepted_response" #NOSONAR
        data = ibisXml.data_accepted_response("StartCounting", "2026-06-03T09:03:05+02:00")
        root = ET.fromstring(data)
        self.assertEqual(ibisXml.operation_name(root), "PassengerCountingService.StartCountingResponse")
        self.assertEqual(ibisXml.first_value(_find_local(root, "DataAccepted")), "true")

    def test_data_accepted_response_rejected(self):
        print "test_data_accepted_response_rejected" #NOSONAR
        data = ibisXml.data_accepted_response("StopCounting", "2026-06-03T09:03:05+02:00", accepted=False)
        root = ET.fromstring(data)
        self.assertEqual(ibisXml.first_value(_find_local(root, "DataAccepted")), "false")
        self.assertIsNone(_find_local(root, "ErrorInformation"))

    def test_data_accepted_response_rejected_with_error_information(self):
        print "test_data_accepted_response_rejected_with_error_information" #NOSONAR
        data = ibisXml.data_accepted_response("StopCounting", "2026-06-03T09:03:05+02:00", False, "core down")
        root = ET.fromstring(data)
        self.assertEqual(ibisXml.first_value(_find_local(root, "ErrorInformation")), "core down")

    def test_data_accepted_response_accepted_omits_error_information(self):
        print "test_data_accepted_response_accepted_omits_error_information" #NOSONAR
        data = ibisXml.data_accepted_response("StopCounting", "2026-06-03T09:03:05+02:00", True, "unused")
        self.assertIsNone(_find_local(ET.fromstring(data), "ErrorInformation"))

    def test_operation_error(self):
        print "test_operation_error" #NOSONAR
        data = ibisXml.operation_error("PassengerCountingService.GetAllDataResponse", "boom")
        root = ET.fromstring(data)
        self.assertEqual(ibisXml.first_value(_find_local(root, "OperationErrorMessage")), "boom")

    def test_first_value_falls_back_to_element_text(self):
        print "test_first_value_falls_back_to_element_text" #NOSONAR
        self.assertEqual(ibisXml.first_value(ET.fromstring("<X>plain</X>")), "plain")

    def test_as_text_passes_unicode_through(self):
        print "test_as_text_passes_unicode_through" #NOSONAR
        self.assertEqual(ibisXml._as_text(u"hola"), u"hola")

    def test_parse_request_single_doorid(self):
        print "test_parse_request_single_doorid" #NOSONAR
        body = ('<PassengerCountingService.RetrieveSpecificDoorDataRequest>'
                '<DoorID><Value>3</Value></DoorID>'
                '</PassengerCountingService.RetrieveSpecificDoorDataRequest>')
        root = ibisXml.parse_request(body)
        self.assertEqual(ibisXml.operation_name(root), "PassengerCountingService.RetrieveSpecificDoorDataRequest")
        self.assertEqual(ibisXml.door_ids(root), ["3"])

    def test_parse_request_doorid_list(self):
        print "test_parse_request_doorid_list" #NOSONAR
        body = ('<PassengerCountingService.StartCountingRequest><DoorIdList>'
                '<DoorID><Value>1</Value></DoorID><DoorID><Value>2</Value></DoorID>'
                '</DoorIdList></PassengerCountingService.StartCountingRequest>')
        root = ibisXml.parse_request(body)
        self.assertEqual(ibisXml.door_ids(root), ["1", "2"])

    def test_parse_request_handles_default_namespace(self):
        print "test_parse_request_handles_default_namespace" #NOSONAR
        body = ('<PassengerCountingService.RetrieveSpecificDoorDataRequest '
                'xmlns="http://www.w3.org/2001/XMLSchema">'
                '<DoorID><Value>5</Value></DoorID>'
                '</PassengerCountingService.RetrieveSpecificDoorDataRequest>')
        root = ibisXml.parse_request(body)
        self.assertEqual(ibisXml.door_ids(root), ["5"])


if __name__ == "__main__":
    unittest.main()
