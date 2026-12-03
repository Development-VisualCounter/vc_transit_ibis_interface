import unittest
from mock import patch, MagicMock

from Utils import xsdValidator


class TestXsdValidator(unittest.TestCase):
    print "TestXsdValidator" #NOSONAR

    def setUp(self):
        xsdValidator._disabled = False
        xsdValidator._compiled.clear()

    def test_unknown_service_is_ignored(self):
        print "test_unknown_service_is_ignored" #NOSONAR
        with patch.object(xsdValidator, "_build_schema") as build:
            xsdValidator.validate("<x/>", "UnknownService")
        self.assertEqual(build.call_count, 0)

    def test_valid_response_logs_no_error(self):
        print "test_valid_response_logs_no_error" #NOSONAR
        schema = MagicMock()
        with patch.object(xsdValidator, "_build_schema", return_value=schema), \
             patch.object(xsdValidator, "log") as logger:
            xsdValidator.validate("<x/>", "PassengerCountingService")
        self.assertEqual(schema.validate.call_count, 1)
        self.assertEqual(logger.error.call_count, 0)

    def test_invalid_response_logs_error(self):
        print "test_invalid_response_logs_error" #NOSONAR
        schema = MagicMock()
        schema.validate.side_effect = Exception("bad element")
        with patch.object(xsdValidator, "_build_schema", return_value=schema), \
             patch.object(xsdValidator, "log") as logger:
            xsdValidator.validate("<x/>", "PassengerCountingService")
        self.assertEqual(logger.error.call_count, 1)

    def test_disables_after_schema_unavailable(self):
        print "test_disables_after_schema_unavailable" #NOSONAR
        with patch.object(xsdValidator, "_build_schema", return_value=None) as build:
            xsdValidator.validate("<x/>", "PassengerCountingService")
            xsdValidator.validate("<x/>", "PassengerCountingService")
        self.assertTrue(xsdValidator._disabled)
        self.assertEqual(build.call_count, 1)

    def test_build_schema_warns_when_library_missing(self):
        print "test_build_schema_warns_when_library_missing" #NOSONAR
        with patch.dict("sys.modules", {"xmlschema": None}), \
             patch.object(xsdValidator, "log") as logger:
            result = xsdValidator._build_schema("PassengerCountingService")
        self.assertIsNone(result)
        self.assertEqual(logger.warning.call_count, 1)


if __name__ == "__main__":
    unittest.main()
