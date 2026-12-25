"""The fixed wording for every rule (section 10 of the requirements). Code adds it to the top
issues in the report and shows it for every failed rule on the screen. It holds no values
from the file. It reaches the report through the top issues tool, so the number check accepts
its one digit (the 8 in UTF-8)."""

from typing import NamedTuple


class Wording(NamedTuple):
    root_cause: str
    impact: str
    next_step: str


WORDING = {
    "FL01": Wording(
        "Lines with a different number of values from the header, often a stray comma or quote.",
        "No location can be used. The file cannot be read, so no other check ran.",
        "Ask the sender for a re-export as UTF-8, comma-separated text, "
        "and tell them which lines failed.",
    ),
    "FL02": Wording(
        "The export ran before any data was added.",
        "There are no locations to model.",
        "Ask the sender whether the file was exported before any data was added.",
    ),
    "FL04": Wording(
        "A column was added twice during the export.",
        "The values of the duplicated field cannot be told apart, so no later check ran.",
        "Ask the sender which column is correct, and for a file with one column per field.",
    ),
    "FL05": Wording(
        "A helper or notes column left in the export.",
        "The extra column is ignored, so nothing in it reaches the model.",
        "Ask the sender whether the column is needed and, if so, which OED field it should be.",
    ),
    "SF01": Wording(
        "The column was left out of the export settings.",
        "Without this required column the model has no value for the field in any location, "
        "and the checks that depend on it did not run.",
        "Ask the sender for a file that includes the column.",
    ),
    "SF02": Wording(
        "The source system does not hold the value, or the export dropped it.",
        "These locations are left out of every calculation that needs the field.",
        "Ask the sender to supply the missing values from their source system.",
    ),
    "SF04": Wording(
        "The values were exported with formatting, or typed by hand.",
        "These values cannot be read as the type OED expects, so they cannot be used as "
        "written. The range check could not run on them.",
        "Ask the sender how these values were exported (for example with currency symbols "
        "or thousands separators) and for a re-export in plain numbers.",
    ),
    "SF05": Wording(
        "A typing slip, or a wrong sign or unit.",
        "These values are outside the range OED allows, so they cannot be trusted as they are.",
        "Ask the sender to confirm these values against their source system.",
    ),
    "SF07a": Wording(
        "Local or older codes rather than OED codes.",
        "The location may not match the model's data for this field.",
        "Ask the sender which code list these values came from, "
        "and whether they were mapped to OED codes.",
    ),
    "SF08": Wording(
        "Dates exported in a local format.",
        "The location may be assigned to the wrong policy period.",
        "Ask the sender which date format their system exports, "
        "and for dates written as YYYY-MM-DD.",
    ),
}
