"""What the configuration page can edit in app_config.json and pcs_config.json, and how each value is checked.

The page builds its form from SCHEMA, and the server checks what the page sends with the same description,
so a value that the form accepts is a value the service can start with.
Keys that are not described here are kept as they are."""
import re

from Protocol.consume.taskTimeSync import DEFAULT_POLL_SECONDS
from Protocol import vdvVersions
from Protocol.publish.passengerCountingService import DEFAULT_OBJECT_CLASSES as SENT_CLASSES, VDV_OBJECT_CLASSES

SECRET_MASK = "********"

LOG_LEVELS = [
    [0, "0 - Nothing"], [1, "1 - Critical"], [2, "2 - Error"], [3, "3 - Warning"],
    [4, "4 - Info"], [5, "5 - Debug"], [6, "6 - Extra debug"], [7, "7 - Deep debug"],
]

# DeviceClassEnumeration, IBIS-IP Enumerations V2.2.
DEVICE_CLASSES = ["OnBoardUnit", "SideDisplay", "FrontDisplay", "InteriorDisplay", "Validator",
                  "TicketVendingMachine", "AnnouncementSystem", "MMI", "VideoSystem", "APC",
                  "MobileInterface", "Other", "TestDevice", "MultiFunctionalDisplay", "CombiDevice"]

DEFAULT_WEB_PORT = 8081
DEFAULT_WEB_USER = "admin"
DEFAULT_TIME_SYNC_SECS = DEFAULT_POLL_SECONDS
# The ObjectClasses sent when app_config.json does not say (vdv.object_classes).
DEFAULT_OBJECT_CLASSES = list(SENT_CLASSES)

_VERSION = re.compile(r"^\d+\.\d+$")
_HOST = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$")
_HOST_PORT = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:\d{1,5})?$")
_DOOR_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,32}$")
_USER = re.compile(r"^[^:\s]{1,32}$")
_LANGUAGE = re.compile(r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})?$")


def _choices(values):
    return [[value, str(value)] for value in values]


def _field(path, label, kind, **extra):
    field = {"path": path, "label": label, "type": kind, "required": True}
    field.update(extra)
    return field


def _version_choices(versions):
    return [[version, label] for version, label in versions]


# show_if: the page shows the field only while every [path, value] holds; a hidden field keeps its value.
_CIS_ON = [["cis", "enabled"], True]


SCHEMA = {
    # "tab" says where the page shows each block. Blocks group fields for the page only: a field keeps its
    # place in app_config.json (path) whatever block shows it.
    "app": [
        {"id": "general", "tab": "settings", "title": "General", "fields": [
            _field(["project_name"], "Project name", "text",
                   help="Shown in the log when the service starts."),
            _field(["APP_CONFIG_VERSION"], "Configuration version", "text",
                   help="Free label to know which configuration is installed."),
            _field(["log_level"], "Log level", "choice", choices=LOG_LEVELS,
                   help="4 - Info is enough in service. 5 and above write much more."),
        ]},
        {"id": "counting", "tab": "settings", "title": "Counting and subscriptions", "fields": [
            _field(["counting_approach"], "Counting approach", "choice",
                   choices=[["cumulative", "cumulative - counts keep growing"],
                            ["per_stop_reset", "per_stop_reset - counts start again at each stop"]]),
            _field(["subscription", "notification_trigger"], "Send notifications", "choice",
                   choices=[["interval", "interval - every N seconds"],
                            ["increment", "increment - when a count changes"],
                            ["door_close", "door_close - when the door closes"],
                            ["leaving_stop", "leaving_stop - when the vehicle leaves the stop (needs the CIS)"]]),
            _field(["subscription", "notification_interval_secs"], "Notification interval (s)", "int",
                   min=1, max=3600, help="How often the service checks whether to notify."),
        ]},
        {"id": "ibis_ip", "tab": "settings", "title": "IBIS-IP device", "fields": [
            _field(["ibis_ip", "http_port"], "HTTP port", "int", min=1, max=65535,
                   help="Port of PassengerCountingService and DeviceManagementService."),
            _field(["ibis_ip", "device_name"], "Device name", "text"),
            _field(["ibis_ip", "manufacturer"], "Manufacturer", "text"),
            _field(["ibis_ip", "device_class"], "Device class", "choice", choices=_choices(DEVICE_CLASSES)),
            _field(["ibis_ip", "web_interface_address"], "Web interface address", "text", format="url",
                   required=False, help="Sent as WebInterfaceAddress in DeviceInformation. Empty to send none."),
        ]},
        {"id": "ftp_upload", "tab": "settings", "title": "Counting report upload (SFTP)", "fields": [
            _field(["ftp_upload", "enabled"], "Enabled", "bool"),
            _field(["ftp_upload", "url"], "Server", "text", format="host", required=False,
                   help="Host name or IP address."),
            _field(["ftp_upload", "port"], "Port", "int", min=1, max=65535),
            _field(["ftp_upload", "user"], "User", "text", required=False),
            _field(["ftp_upload", "pwd"], "Password", "secret", required=False),
            _field(["ftp_upload", "dest_path"], "Remote folder", "text", format="path"),
            _field(["ftp_upload", "timeout_secs"], "Timeout (s)", "int", min=1, max=600),
            _field(["ftp_upload", "delay_secs"], "Delay before sending (s)", "int", min=0, max=3600),
        ]},
        {"id": "vdv_versions", "tab": "vdv", "title": "IBIS-IP versions", "fields": [
            _field(["vdv", "pcs_version"], "PassengerCountingService (VDV 301-2-8)", "choice",
                   default=vdvVersions.DEFAULT_PCS_VERSION, choices=_version_choices(vdvVersions.PCS_VERSIONS),
                   help="Offered by this counter. Announced as IBIS-IP-Version in ServiceInformation and on the "
                        "network."),
            _field(["vdv", "dms_version"], "DeviceManagementService (VDV 301-2-0)", "choice",
                   default=vdvVersions.DEFAULT_DMS_VERSION, choices=_version_choices(vdvVersions.DMS_VERSIONS),
                   help="Offered by this counter. Announced like the one above."),
            _field(["cis", "version"], "CustomerInformationService (VDV 301-2-3)", "choice",
                   default=vdvVersions.DEFAULT_CIS_VERSION, choices=_version_choices(vdvVersions.CIS_VERSIONS),
                   help="Read from the CIS. Use the version the CIS sends: fields newer than it are left empty."),
        ],
         # Shown under the fields: services with a single published version, which cannot be changed.
         "fixed": [[name, part, version] for name, part, version in vdvVersions.FIXED_VERSIONS]},
        {"id": "vdv_classes", "tab": "vdv", "title": "Object classes (PassengerCountingService)", "fields": [
            _field(["vdv", "object_classes"], "ObjectClasses sent", "class_list", required=False,
                   default=DEFAULT_OBJECT_CLASSES, vdv_classes=list(VDV_OBJECT_CLASSES),
                   sources=[["Adult", "Adult + Unknown"], ["Child", "Kid"], ["Bike", "Bicycle"],
                            ["WheelChair", "WheelChair"], ["Pram", "BabyBuggy"]],
                   help="Only the ObjectClasses ticked are sent, in the VDV order. VDV counts persons as "
                        "Adult + Child, so the persons the sensor could not classify (Unknown) are added to Adult."),
        ]},
        {"id": "time_sync", "tab": "vdv", "title": "Time (TimeService, VDV 301-2-10)", "fields": [
            _field(["time_sync", "enabled"], "Synchronise the clock", "bool", default=True),
            _field(["time_sync", "poll_secs"], "Synchronise every (s)", "int", min=16, max=86400,
                   default=DEFAULT_TIME_SYNC_SECS, show_if=[[["time_sync", "enabled"], True]],
                   help="Sent to the time server as POLL. If the server answers with a POLL of its own, "
                        "between 16 s and 36 h, that one is used instead."),
            _field(["ibis_ip", "sntp_override"], "Fixed time server", "text", format="host_port", required=False,
                   show_if=[[["time_sync", "enabled"], True]],
                   help="host or host:port. Empty to find the TimeService on the network."),
        ]},
        {"id": "gnss", "tab": "vdv", "title": "Position (GNSSLocationService, VDV 301-2-5)", "fields": [
            _field(["gnss", "enabled"], "Receive the position", "bool", default=True),
            _field(["ibis_ip", "gnss_multicast"], "GNSS multicast address", "text", format="multicast",
                   show_if=[[["gnss", "enabled"], True]]),
            _field(["ibis_ip", "gnss_port"], "GNSS port", "int", min=1, max=65535,
                   show_if=[[["gnss", "enabled"], True]]),
        ]},
        {"id": "cis", "tab": "vdv", "title": "Journey data (CustomerInformationService, VDV 301-2-3)", "fields": [
            _field(["cis", "enabled"], "Read the journey data", "bool", default=True),
            _field(["cis", "mode"], "Mode", "choice", default="subscribe", show_if=[_CIS_ON],
                   choices=[["subscribe", "subscribe - the CIS sends changes"],
                            ["poll", "poll - ask the CIS every N seconds"]]),
            _field(["cis", "poll_secs"], "Poll interval (s)", "int", min=1, max=3600, default=5,
                   show_if=[_CIS_ON, [["cis", "mode"], "poll"]], help="How often the CIS is asked."),
            _field(["cis", "resubscribe_secs"], "Renew the subscription every (s)", "int", min=5, max=86400,
                   default=60, show_if=[_CIS_ON, [["cis", "mode"], "subscribe"]],
                   help="Also how often to try again while the CIS does not accept the subscription."),
            _field(["cis", "language"], "Language", "text", format="language", required=False, default="",
                   show_if=[_CIS_ON],
                   help="Language of the texts read, e.g. it, en, de. Empty: the CIS DefaultLanguage. "
                        "A text without this language falls back to the first one sent."),
        ]},
        {"id": "config_web", "tab": "access", "title": "This configuration page", "fields": [
            _field(["config_web", "port"], "Port", "int", min=1, max=65535, default=DEFAULT_WEB_PORT),
            _field(["config_web", "user"], "User", "text", format="user", default=DEFAULT_WEB_USER),
        ]},
    ],
    "pcs": {
        "version": _field(["PCS_CONFIG_VERSION"], "Doors configuration version", "text"),
        "door_fields": [
            _field(["ip_forth_octet"], "Last number of the IP", "int", min=1, max=254,
                   help="The counter whose IP ends in this number takes this door."),
            _field(["door_number"], "Door number", "int", min=1, max=999),
            _field(["door_id"], "Door ID (DoorID)", "text"),
            _field(["profile"], "Profile", "text"),
        ],
    },
}

SECRET_PATHS = [["ftp_upload", "pwd"], ["config_web", "password_hash"]]


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_text(value):
    try:
        return isinstance(value, basestring)
    except NameError:  # pragma: no cover - Python 3
        return isinstance(value, str)


def get_path(data, path):
    for key in path:
        if not isinstance(data, dict) or key not in data:
            return None
        data = data[key]
    return data


def has_path(data, path):
    for key in path:
        if not isinstance(data, dict) or key not in data:
            return False
        data = data[key]
    return True


def set_path(data, path, value):
    for key in path[:-1]:
        data = data.setdefault(key, {})
    data[path[-1]] = value


def _format_error(kind, value):
    if kind == "version" and not _VERSION.match(value):
        return "Use two numbers separated by a dot, e.g. 2.1"
    if kind == "url" and value and not (value.startswith("http://") or value.startswith("https://")):
        return "Must start with http:// or https://"
    if kind == "host" and value and not _HOST.match(value):
        return "Not a valid host name or IP address"
    if kind == "host_port" and value:
        if not _HOST_PORT.match(value):
            return "Use host or host:port"
        port = value.partition(":")[2]
        if port and not 1 <= int(port) <= 65535:
            return "Port must be between 1 and 65535"
    if kind == "multicast" and not _is_multicast(value):
        return "Must be an IPv4 multicast address (224.0.0.0 to 239.255.255.255)"
    if kind == "path" and not value.startswith("/"):
        return "Must start with /"
    if kind == "user" and not _USER.match(value):
        return "1 to 32 characters, no spaces or colons"
    if kind == "language" and not _LANGUAGE.match(value):
        return "Use a language code, e.g. it, en or de-CH"
    return None


def _class_list_error(field, value):
    """vdv.object_classes: list of the ObjectClasses sent."""
    if not isinstance(value, list):
        return "Must be a list of ObjectClasses"
    for object_class in value:
        if object_class not in field["vdv_classes"]:
            return "{} cannot be sent. Choose from: {}".format(object_class, ", ".join(field["vdv_classes"]))
    if len(set(value)) != len(value):
        return "An ObjectClass is listed twice"
    if not value:
        return "Send at least one ObjectClass"
    return None


def _is_multicast(value):
    parts = value.split(".")
    if len(parts) != 4 or not all(part.isdigit() and int(part) <= 255 for part in parts):
        return False
    return 224 <= int(parts[0]) <= 239


def check_field(field, data):
    """Error message for this field in data, or None. A missing field with a default is fine."""
    if not has_path(data, field["path"]):
        optional = "default" in field or not field.get("required", True)
        return None if optional else "Missing"
    value = get_path(data, field["path"])
    kind = field["type"]
    if kind == "int":
        if not _is_int(value):
            return "Must be a whole number"
        if not field.get("min", value) <= value <= field.get("max", value):
            return "Must be between {} and {}".format(field["min"], field["max"])
        return None
    if kind == "bool":
        return None if isinstance(value, bool) else "Must be true or false"
    if kind == "class_list":
        return _class_list_error(field, value)
    if kind == "choice":
        allowed = [choice[0] for choice in field["choices"]]
        # Same kind as the allowed values, so true does not pass for 1 nor "1" for 1.
        if value in allowed and _is_int(value) == _is_int(allowed[0]):
            return None
        return "Must be one of: {}".format(", ".join(str(a) for a in allowed))
    if not _is_text(value):
        return "Must be text"
    if not value.strip():
        return "Required" if field.get("required", True) else None
    if "format" in field:
        return _format_error(field["format"], value)
    return None


def _app_field(path):
    for section in SCHEMA["app"]:
        for field in section["fields"]:
            if field["path"] == path:
                return field
    return None


def is_shown(field, app):
    """False when the field does not apply (show_if); the page hides it and its value is not checked."""
    for path, expected in field.get("show_if", []):
        if has_path(app, path):
            value = get_path(app, path)
        else:
            value = (_app_field(path) or {}).get("default")
        if value != expected or type(value) is not type(expected):
            return False
    return True


def validate_app(app):
    errors = {}
    if not isinstance(app, dict):
        return {"": "app_config.json must be a JSON object"}
    for section in SCHEMA["app"]:
        for field in section["fields"]:
            if not is_shown(field, app):
                continue
            error = check_field(field, app)
            if error:
                errors[".".join(field["path"])] = error
    ftp = app.get("ftp_upload")
    if isinstance(ftp, dict) and ftp.get("enabled") is True:
        for key in ("url", "user"):
            if not (_is_text(ftp.get(key)) and ftp.get(key).strip()):
                errors.setdefault("ftp_upload." + key, "Required when the upload is enabled")
    if get_path(app, ["cis", "enabled"]) is False and \
            get_path(app, ["subscription", "notification_trigger"]) == "leaving_stop":
        errors.setdefault("subscription.notification_trigger",
                          "leaving_stop needs the journey data: turn the CustomerInformationService on (VDV tab)")
    web_port = get_path(app, ["config_web", "port"]) or DEFAULT_WEB_PORT
    if web_port == get_path(app, ["ibis_ip", "http_port"]):
        errors.setdefault("config_web.port", "Must be different from the IBIS-IP HTTP port")
        errors.setdefault("ibis_ip.http_port", "Must be different from the configuration page port")
    return errors


def validate_pcs(pcs):
    if not isinstance(pcs, dict):
        return {"": "pcs_config.json must be a JSON object"}
    errors = {}
    error = check_field(SCHEMA["pcs"]["version"], pcs)
    if error:
        errors["PCS_CONFIG_VERSION"] = error
    doors = pcs.get("PCS")
    if not isinstance(doors, dict) or not doors:
        errors["PCS"] = "Add at least one door"
        return errors
    seen_octets = {}
    for name, door in doors.items():
        prefix = "PCS." + name
        if not _DOOR_NAME.match(name):
            errors[prefix] = "Door name: 1 to 32 letters, digits, _ . or -"
        if not isinstance(door, dict):
            errors[prefix] = "Must be a JSON object"
            continue
        for field in SCHEMA["pcs"]["door_fields"]:
            error = check_field(field, door)
            if error:
                errors[prefix + "." + field["path"][0]] = error
        octet = door.get("ip_forth_octet")
        if _is_int(octet):
            if octet in seen_octets:
                errors[prefix + ".ip_forth_octet"] = "Same IP number as door {}".format(seen_octets[octet])
            seen_octets[octet] = name
    return errors
