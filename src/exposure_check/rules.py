"""The rule definitions from section 3 of docs/requirements/F3-slice1.md."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    id: str
    defect: str
    business_rule: str
    severity: str
    depends_on: tuple[str, ...]
    message: str


# In the order the rules run.
RULES = {
    rule.id: rule
    for rule in [
        Rule(
            "FL01",
            "File cannot be parsed",
            "IF the file cannot be read (encoding, delimiter, broken quoting, ragged rows) "
            "THEN stop processing that file and report the failing lines.",
            "Blocking",
            (),
            "Cannot read {file}: {n} malformed rows (first at line {line}).",
        ),
        Rule(
            "FL02",
            "Empty file",
            "IF the file has a header but no rows THEN report and skip.",
            "Blocking",
            ("FL01",),
            "{file} contains no rows.",
        ),
        Rule(
            "FL04",
            "Duplicate column",
            "IF two columns map to the same OED field THEN stop: values cannot be attributed.",
            "Blocking",
            ("FL01",),
            "{file} has two columns for {field}.",
        ),
        Rule(
            "FL05",
            "Non-OED column",
            "IF a column name is not an OED field THEN report it.",
            "Warning",
            ("FL01",),
            "Column '{col}' is not an OED field and was ignored.",
        ),
        Rule(
            "SF01",
            "Required column missing",
            "IF column for a required field is absent from the file THEN fail the file for "
            "that field. No row-level checks run on it.",
            "Blocking",
            ("FL01", "FL04"),
            "Required column {field} is missing from {file}. "
            "Checks that depend on it were not run.",
        ),
        Rule(
            "SF02",
            "Required value blank",
            "IF value is blank, null or whitespace in a required field THEN flag the row. "
            "Exclude the row from every calculation that needs the field.",
            "Error",
            ("SF01",),
            "{n} rows in {file} have no {field} (required). "
            "These rows are excluded from calculations that need {field}.",
        ),
        Rule(
            "SF04",
            "Wrong data type",
            "IF value cannot be parsed as the declared type (text, currency symbols, thousands "
            "separators, decimals in an integer field) THEN flag. Never coerce silently.",
            "Error",
            (),
            "{n} values in {field} are not valid {type} (e.g. '{example}').",
        ),
        Rule(
            "SF05",
            "Outside OED valid range",
            "IF numeric value is below min or above max of the OED valid range THEN flag.",
            "Error",
            ("SF04",),
            "{n} values in {field} fall outside the OED range {range}.",
        ),
        Rule(
            "SF07a",
            "Invalid code (core lists)",
            "IF value is not in the OED code list THEN flag. Checks CountryCode, "
            "OccupancyCode and ConstructionCode only.",
            "Error",
            (),
            "{n} rows use {field} codes not in OED {version}: {values}.",
        ),
        Rule(
            "SF08",
            "Invalid date",
            "IF value is not YYYY-MM-DD or is not a real calendar date THEN flag.",
            "Error",
            (),
            "{n} values in {field} are not valid YYYY-MM-DD dates.",
        ),
    ]
}

# If one of these fails, no later rule runs on the file.
STOPS_THE_FILE = ("FL01", "FL02", "FL04")
