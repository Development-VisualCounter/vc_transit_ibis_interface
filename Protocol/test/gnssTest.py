import unittest

from Protocol.consume.taskGnss import GnssListenerTask

_SAMPLE = (
    '<GNSSLocationService.Data>'
    '<latitude><Degree><Value>50.78875</Value></Degree><Direction><Value>N</Value></Direction></latitude>'
    '<longitude><Degree><Value>6.06268</Value></Degree><Direction><Value>E</Value></Direction></longitude>'
    '<NumberOfSatellites><Value>7</Value></NumberOfSatellites>'
    '<SignalQuality>GPS</SignalQuality>'
    '<SpeedOverGround><Value>0</Value></SpeedOverGround>'
    '<GNSSType>GPS</GNSSType>'
    '<GNSSCoordinateSystem>WGS84</GNSSCoordinateSystem>'
    '</GNSSLocationService.Data>'
)


class TestGnssMethods(unittest.TestCase):
    print "TestGnssMethods" #NOSONAR

    def test_latitude(self):
        print "test_latitude" #NOSONAR
        result = GnssListenerTask.parse(_SAMPLE)
        self.assertEqual(result["latitude"], {"degree": "50.78875", "direction": "N"})

    def test_longitude(self):
        print "test_longitude" #NOSONAR
        result = GnssListenerTask.parse(_SAMPLE)
        self.assertEqual(result["longitude"], {"degree": "6.06268", "direction": "E"})

    def test_speed_and_satellites(self):
        print "test_speed_and_satellites" #NOSONAR
        result = GnssListenerTask.parse(_SAMPLE)
        self.assertEqual(result["speed"], "0")
        self.assertEqual(result["satellites"], "7")

    def test_handles_default_namespace(self):
        print "test_handles_default_namespace" #NOSONAR
        namespaced = _SAMPLE.replace(
            "<GNSSLocationService.Data>",
            '<GNSSLocationService.Data xmlns="http://www.w3.org/2001/XMLSchema">')
        result = GnssListenerTask.parse(namespaced)
        self.assertEqual(result["latitude"]["degree"], "50.78875")

    def test_scalar_reads_direct_text_without_value(self):
        print "test_scalar_reads_direct_text_without_value" #NOSONAR
        body = ('<GNSSLocationService.Data>'
                '<SpeedOverGround>9</SpeedOverGround>'
                '</GNSSLocationService.Data>')
        self.assertEqual(GnssListenerTask.parse(body)["speed"], "9")

    def test_missing_coordinates_return_none(self):
        print "test_missing_coordinates_return_none" #NOSONAR
        body = ('<GNSSLocationService.Data>'
                '<SpeedOverGround><Value>5</Value></SpeedOverGround>'
                '</GNSSLocationService.Data>')
        result = GnssListenerTask.parse(body)
        self.assertIsNone(result["latitude"])
        self.assertIsNone(result["longitude"])
        self.assertEqual(result["speed"], "5")


if __name__ == "__main__":
    unittest.main()
