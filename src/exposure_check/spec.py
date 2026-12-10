"""OED field definitions and code lists, taken from ods-tools. Nothing is typed by hand."""

from ods_tools.oed import OedSchema

VERSION = "5.0.0"

_schema = OedSchema.from_oed_schema_info(VERSION).schema
FIELDS = _schema["input_fields"]["Loc"]
REQUIRED_FIELDS = [
    f["Input Field Name"] for f in FIELDS.values() if f["Property field status"] == "R"
]


_TYPE_NAMES = {
    "int": "whole number",
    "smallint": "whole number",
    "tinyint": "whole number",
    "float": "number",
    "decimal": "number",
    "date": "date",
    "smalldatetime": "date",
}


def data_type(name: str) -> str:
    """'whole number', 'number', 'date' or 'text'."""
    return _TYPE_NAMES.get(field_info(name)["Data Type"], "text")


def field_info(column: str) -> dict | None:
    """The OED definition for a column name, or None if it is not an OED field."""
    return OedSchema.column_to_field([column], FIELDS).get(column)


def field_name(column: str) -> str | None:
    """The OED field a column maps to. Capitals and surrounding spaces are ignored."""
    info = field_info(column)
    if info is None:
        return None
    name = info["Input Field Name"]
    # Open-ended fields (FlexiLocZZZ, GeogNameXX) allow many different columns.
    if name.endswith(("XX", "ZZZ")):
        return column.strip()
    return name
