"""Which OED file this is, worked out from its column names alone (section 14)."""

import os

from dotenv import dotenv_values

from .agent.settings import ENV_FILE

LOCATION = "Location"
UNKNOWN = "unknown"


def detect_file_type(header: list[str]) -> str:
    """ReinsInfo, ReinsScope, Account, Location or unknown. The first match in this order wins.

    Capitals and surrounding spaces in column names are ignored, as in the checks.
    The file name and the values are never used. An unreadable file has no header: unknown.
    """
    columns = {column.strip().lower() for column in header}
    if "reinstype" in columns:
        return "ReinsInfo"
    if "reinsnumber" in columns:
        return "ReinsScope"
    if "polnumber" in columns:
        return "Account"
    if "locnumber" in columns:
        return LOCATION
    return UNKNOWN


def detection_is_on() -> bool:
    """FILE_TYPE_DETECTION=on in .env or the environment. Anything else, or nothing, is off."""
    values = {**dotenv_values(ENV_FILE), **os.environ}
    return (values.get("FILE_TYPE_DETECTION") or "").strip().lower() == "on"


def file_type_of(header: list[str]) -> str:
    """The type to store. Slice 1 accepts the Location file only, so unless the rule
    is switched on, every file is stored as Location."""
    return detect_file_type(header) if detection_is_on() else LOCATION
