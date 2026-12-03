import re
from xml.etree import ElementTree as ET

XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
# An inline formatting tag inside a text (<b>, </b>, <icon type="P+R">, <br/>...).
_INLINE_TAG = re.compile(r"</?[A-Za-z][^<>]*>")


def value_element(tag, value):
    element = ET.Element(tag)
    value_node = ET.SubElement(element, "Value")
    value_node.text = _as_text(value)
    return element


def text_element(tag, text):
    element = ET.Element(tag)
    element.text = _as_text(text)
    return element


def response_root(name):
    root = ET.Element(name)
    root.set("xmlns:xsi", XSI_NS)
    return root


def to_bytes(element):
    return ET.tostring(element, encoding="UTF-8")


def format_datetime(moment, offset_seconds):
    return moment.strftime("%Y-%m-%dT%H:%M:%S") + _offset(offset_seconds)


def data_accepted_response(operation, timestamp, accepted=True, error_information=None):
    root = response_root("PassengerCountingService.{}Response".format(operation))
    data = ET.SubElement(root, "DataAcceptedResponseData")
    data.append(value_element("TimeStamp", timestamp))
    data.append(value_element("DataAccepted", "true" if accepted else "false"))
    if not accepted and error_information:
        data.append(value_element("ErrorInformation", error_information))
    return to_bytes(root)


def subscription_response(service, operation, active=True):
    root = response_root("{}.{}Response".format(service, operation))
    root.append(value_element("Active", "true" if active else "false"))
    return to_bytes(root)


def operation_error(root_name, message):
    root = response_root(root_name)
    root.append(value_element("OperationErrorMessage", message))
    return to_bytes(root)


def parse_request(body):
    return ET.fromstring(body)


def operation_name(root):
    return _local(root.tag)


def door_ids(root):
    ids = []
    for element in root.iter():
        if _local(element.tag) == "DoorID":
            ids.append(first_value(element))
    return ids


def first_value(element):
    for child in element:
        if _local(child.tag) == "Value":
            return child.text
    return element.text


def find(element, localname):
    if element is None:
        return None
    for child in element.iter():
        if _local(child.tag) == localname:
            return child
    return None


def scalar(element, localname):
    node = find(element, localname)
    if node is None:
        return None
    value = find(node, "Value")
    return value.text if value is not None else node.text


def children(element, localname):
    """Direct children only, so a nested element of the same name (e.g. in a Connection) is never taken."""
    if element is None:
        return []
    return [child for child in element if _local(child.tag) == localname]


def child(element, localname):
    found = children(element, localname)
    return found[0] if found else None


def child_scalar(element, localname):
    """Value of a direct child: its <Value> for IBIS-IP.* types, its text for enumerations."""
    return node_value(child(element, localname))


def node_value(node):
    if node is None:
        return None
    for value in node:
        if _local(value.tag) == "Value":
            return value.text
    return node.text


def display_text(node):
    """Value of an InternationalTextType without inline formatting (VDV 301-2-1, 1.17): a device that does
    not support a formatting element drops its tags and keeps its content ("Westend <icon>[P+R]</icon>"
    -> "Westend [P+R]"). Covers tags sent escaped inside the text and tags sent as XML elements."""
    if node is None:
        return None
    value = child(node, "Value")
    text = "".join(value.itertext()) if value is not None else node.text
    return _INLINE_TAG.sub("", text) if text else None


def texts_in_language(element, localname, language=None):
    """Values of the InternationalTextType children `localname`: those in `language`, or all of them
    when none is in that language. Several in the same language are lines of one multiline text."""
    texts = children(element, localname)
    if language:
        wanted = _language(language)
        in_language = [text for text in texts if _language(child_scalar(text, "Language")) == wanted]
        texts = in_language or texts
    return [display_text(text) for text in texts]


def international_text(element, localname, language=None):
    """One InternationalTextType child: the first one in `language` if present, otherwise the first."""
    texts = texts_in_language(element, localname, language)
    return texts[0] if texts else None


def _language(language):
    return (language or "").strip().lower().split("-")[0]


def _local(tag):
    return tag.split("}")[-1]


def _as_text(value):
    if isinstance(value, unicode):
        return value
    if isinstance(value, str):
        return value.decode("utf-8")
    return str(value)


def _offset(offset_seconds):
    sign = "+" if offset_seconds >= 0 else "-"
    total = abs(int(offset_seconds))
    return "{}{:02d}:{:02d}".format(sign, total // 3600, (total % 3600) // 60)
