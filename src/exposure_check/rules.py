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

# What each rule checks, in plain English, for the info icon on screen.
DESCRIPTIONS = {
    "FL01": "Checks that the file can be read: UTF-8 text, separated by commas, with "
    "matching quotes and the same number of values on every line. If not, nothing else "
    "is checked.",
    "FL02": "Checks that the file has data. If there are column headings but no rows, "
    "nothing else is checked.",
    "FL04": "Checks that no field appears in two columns. If one does, there is no way "
    "to tell which values to use, so no further checks run.",
    "FL05": "Looks for columns that are not part of the OED format. Their contents are "
    "ignored.",
    "SF01": "Checks that every required column is in the file. If one is missing, the "
    "checks on its values cannot run.",
    "SF02": "Checks that every row has a value in each required column. An empty cell, "
    "only spaces or the word NULL counts as missing. Such rows are left out of any "
    "calculation that needs the value.",
    "SF04": "Checks that each value is the right kind, such as a number where a number "
    "is expected. Currency symbols, commas in numbers, text, or decimals where a whole "
    "number is needed are flagged. Nothing is converted.",
    "SF05": "Checks that each number is within the limits OED allows, such as a latitude "
    "between -90 and 90. Values of the wrong kind are not checked.",
    "SF07a": "Checks that each country, occupancy and construction code is on the "
    "official OED list.",
    "SF08": "Checks that each date is written as year-month-day (for example 2026-01-31) "
    "and exists in the calendar.",
}

# One short sentence per rule, for the screen when the rule passed. {required} is the number
# of required columns, counted from the OED spec.
PASSED_TEXT = {
    "FL01": "The file can be read",
    "FL02": "The file has data",
    "FL04": "No field appears in two columns",
    "FL05": "Every column is an OED field",
    "SF01": "All {required} required columns are in the file",
    "SF02": "Every row has a value in all required fields",
    "SF04": "Every value in a number field is a valid number",
    "SF05": "Every number is within the OED range",
    "SF07a": "Every country, occupancy and construction code is on the OED list",
    "SF08": "Every date exists and is written as YYYY-MM-DD",
}

# If one of these fails, no later rule runs on the file.
STOPS_THE_FILE = ("FL01", "FL02", "FL04")
