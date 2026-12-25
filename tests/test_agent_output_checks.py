"""Section 10: every number comes from a tool result; every rule ID comes with its name."""

import pytest

from exposure_check.agent.output_checks import add_rule_names, unverified_numbers

CALLS = [
    {"tool": "t", "input": {}, "output": {"failed": 4, "rows": [5, 6], "value": "£260000"}},
    {"tool": "t", "input": {}, "output": {"message": "not valid (e.g. '60,000')", "v": "5.0.0"}},
]


@pytest.mark.parametrize(
    "answer",
    [
        "4 values failed, in rows 5 and 6.",
        "Row 5 holds £260000 and another holds '60,000'.",
        "OED 5.0.0",
        "SF04 and SF07a failed.",  # rule IDs are not figures
        "1. First\n2. Second\n3) Third",  # list numbering is not a figure
        "Nothing to count here.",
    ],
)
def test_numbers_from_the_tool_results_are_accepted(answer):
    assert unverified_numbers(answer, CALLS) == []


@pytest.mark.parametrize(
    "answer, wrong",
    [
        ("9 values failed.", ["9"]),
        ("That is 20% of rows.", ["20"]),
        ("Rows 5, 6 and 7.", ["7"]),
        ("The total is 260,000.", ["260,000"]),  # reformatted, so not what the tool said
    ],
)
def test_other_numbers_are_reported(answer, wrong):
    assert unverified_numbers(answer, CALLS) == wrong


def test_a_number_the_user_asked_about_is_accepted():
    assert unverified_numbers("Row 99 has no findings.", CALLS, "What about row 99?") == []


def test_without_tool_results_every_number_is_reported():
    assert unverified_numbers("4 rows.", []) == ["4"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("SF04 failed.", "SF04 Wrong data type failed."),
        ("See SF07a.", "See SF07a Invalid code (core lists)."),
        ("SF04 Wrong data type failed.", "SF04 Wrong data type failed."),
        ("SF04 (Wrong data type)", "SF04 (Wrong data type)"),
        ("SF04: wrong data type", "SF04: wrong data type"),
        ("**SF04** Wrong data type", "**SF04** Wrong data type"),
        ("Wrong data type (SF04)", "Wrong data type (SF04)"),
        ("Based on [SF04, SF07a] only.", "Based on [SF04, SF07a] only."),  # IDs in brackets stay bare
        ("SF05 fails. [SF05]", "SF05 Outside OED valid range fails. [SF05]"),
        (
            "Blocked by SF04.",
            "Blocked by SF04 Wrong data type.",
        ),
    ],
)
def test_rule_names_are_added_where_missing(text, expected):
    assert add_rule_names(text) == expected
