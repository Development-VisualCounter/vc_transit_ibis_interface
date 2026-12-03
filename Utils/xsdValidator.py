import logging
import os
import sys

from Utils.logSupport import log

logging.getLogger("xmlschema").setLevel(logging.WARNING)
logging.getLogger("elementpath").setLevel(logging.WARNING)

_SCHEMAS = {
    "PassengerCountingService": "IBIS-IP_PassengerCountingService_V2.1_local.xsd",
    "DeviceManagementService": "IBIS-IP_DeviceManagementService_V2.2.xsd",
}

_compiled = {}
_disabled = False


def validate(xml_bytes, service):
    global _disabled
    if _disabled or service not in _SCHEMAS:
        return
    schema = _build_schema(service)
    if schema is None:
        _disabled = True
        return
    try:
        schema.validate(xml_bytes)
    except Exception as error:
        log.error("XsdValidator --> {} response does not match XSD: {}".format(service, error))


def _build_schema(service):
    if service not in _compiled:
        try:
            import xmlschema
            _compiled[service] = xmlschema.XMLSchema(os.path.join(_schema_dir(), _SCHEMAS[service]))
        except Exception as error:
            log.warning("XsdValidator --> validation disabled: {}".format(error))
            return None
    return _compiled[service]


def _schema_dir():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, "Protocol", "schemas")
