"""VDV 301 versions of each service, and what the service does differently in each one.

Only versions published by VDV (https://www.vdv.de/ip-kom-oev.aspx) whose differences are documented are offered.
The configured version is announced as IBIS-IP-Version (ServiceInformation and the network announcement)
and, where the standard changed, changes what the service does."""

PCS = "PassengerCountingService"
DMS = "DeviceManagementService"
CIS = "CustomerInformationService"

# (version, what it means for this counter), newest first.
PCS_VERSIONS = [
    ("2.1", "2.1 - GetCountingState and SubscribeCountingState offered"),
    ("1.0", "1.0 - without the CountingState operations (added in 2.1)"),
]
DMS_VERSIONS = [
    ("2.2", "2.2"),
    ("2.4", "2.4 - same operations; error messages optional, as this service already sends them"),
]
CIS_VERSIONS = [
    ("2.3", "2.3 - all fields, including the 2.3 ones"),
    ("2.2", "2.2 - without the 2.3 fields"),
    ("2.0", "2.0 - without the 2.2 and 2.3 fields, first DisplayContent"),
]

DEFAULT_PCS_VERSION = "2.1"
DEFAULT_DMS_VERSION = "2.2"
DEFAULT_CIS_VERSION = "2.3"

# Services with a single published version: shown, not configurable.
FIXED_VERSIONS = [
    ("TimeService (read)", "VDV 301-2-10", "1.0"),
    ("GNSSLocationService (read)", "VDV 301-2-5", "1.0"),
    ("Common structures and enumerations", "VDV 301-2-1", "2.2"),
]


def _numbers(version):
    try:
        return tuple(int(part) for part in str(version).split("."))
    except ValueError:
        return (0,)


def at_least(version, minimum):
    return _numbers(version) >= _numbers(minimum)


def _choice(value, versions, default):
    allowed = [version for version, _ in versions]
    return value if value in allowed else default


def pcs_version(app_config):
    """vdv.pcs_version; before it existed, vdv_version was announced for every service."""
    vdv = app_config.get("vdv", {})
    return _choice(vdv.get("pcs_version") or app_config.get("vdv_version"), PCS_VERSIONS, DEFAULT_PCS_VERSION)


def dms_version(app_config):
    return _choice(app_config.get("vdv", {}).get("dms_version"), DMS_VERSIONS, DEFAULT_DMS_VERSION)


def cis_version(app_config):
    return _choice(app_config.get("cis", {}).get("version"), CIS_VERSIONS, DEFAULT_CIS_VERSION)
