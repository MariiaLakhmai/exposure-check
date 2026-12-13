"""The facts behind the report (section 10): top issues, patterns and the verdict.
All of it is worked out by code."""

import json

import pytest
from agent_helpers import toolbox_for
from helpers import ALL_FILES, expected_by_file, run_file

from exposure_check.agent.report_facts import MAX_ISSUES, patterns, top_issues, verdict
from exposure_check.agent.report_text import WORDING
from exposure_check.results import FAILED, make_result
from exposure_check.rules import RULES


def failed(rule_id, field="", row=None, value="", message="msg"):
    return make_result("f.csv", rule_id, field=field, row=row, value=value, result=FAILED, message=message)


def tool(tmp_path, file_name, name):
    return json.loads(toolbox_for(tmp_path, file_name).call(name, {}))


# ---- the fixed wording
def test_every_rule_has_fixed_wording_that_holds_no_values():
    assert set(WORDING) == set(RULES)
    for rule_id, wording in WORDING.items():
        for text in wording:
            assert text.strip().endswith("."), rule_id
            digits = "".join(ch for ch in text if ch.isdigit())
            assert digits in ("", "8"), f"{rule_id}: {text}"  # the 8 in UTF-8


# ---- top issues
def test_top_issues_for_the_row_errors_file(tmp_path):
    output = tool(tmp_path, "loc_row_errors.csv", "get_top_issues")
    assert [i["rule"].split()[0] for i in output["issues"]] == [
        "SF04", "SF05", "SF02", "SF07a", "SF08",
    ]  # fmt: skip
    assert output["not_shown"] == ["FL05 Non-OED column (Warning)"]
    first = output["issues"][0]
    assert first["what"] == (
        "4 values in 4 rows: BuildingTIV (row 5), ContentsTIV (row 6), YearBuilt (row 7), "
        "OtherTIV (row 8). Example: '£260000' in BuildingTIV, row 5."
    )
    assert first["example_values"][0] == {"field": "BuildingTIV", "row": 5, "value": "£260000"}
    assert len(first["example_values"]) == 3
    assert first["possible_root_cause"] == WORDING["SF04"].root_cause
    assert first["possible_impact"] == WORDING["SF04"].impact
    assert first["next"] == WORDING["SF04"].next_step


def test_the_rows_in_each_issue_match_the_answer_key(tmp_path):
    expected = expected_by_file()["loc_row_errors.csv"]
    for issue in tool(tmp_path, "loc_row_errors.csv", "get_top_issues")["issues"]:
        rule_id = issue["rule"].split()[0]
        assert issue["rows_affected"] == len(expected[rule_id].failed_rows)


def test_a_blank_value_has_no_quoted_example(tmp_path):
    issue = tool(tmp_path, "loc_row_errors.csv", "get_top_issues")["issues"][2]
    assert issue["rule"] == "SF02 Required value blank"
    assert issue["what"].endswith("Example: a blank value in LocNumber, row 2.")


def test_a_rule_that_fails_the_whole_file_quotes_its_message(tmp_path):
    [issue] = tool(tmp_path, "loc_fl01_ragged_rows.csv", "get_top_issues")["issues"]
    assert issue["what"] == "Cannot read loc_fl01_ragged_rows.csv: 2 malformed rows (first at line 3)."
    assert issue["example_values"] == []


def test_a_clean_file_has_no_issues(tmp_path):
    assert tool(tmp_path, "loc_clean.csv", "get_top_issues") == {"issues": [], "not_shown": []}


def test_issues_are_ordered_by_severity_then_rows_then_run_order():
    results = [
        failed("FL05", field="Notes"),  # a Warning
        failed("SF02", "LocNumber", row=1),
        failed("SF04", "BuildingTIV", row=1),
        failed("SF04", "BuildingTIV", row=2),
        failed("SF08", "LocInceptionDate", row=3),  # ties SF02 on one row: SF02 runs first
        failed("FL01", message="Cannot read f.csv"),  # Blocking, so first of all
    ]
    ids = [i["rule"].split()[0] for i in top_issues(results)["issues"]]
    assert ids == ["FL01", "SF04", "SF02", "SF08", "FL05"]


def test_at_most_five_issues_and_the_rest_are_named():
    results = [failed(r, "F", row=1) for r in ["SF02", "SF04", "SF05", "SF07a", "SF08"]]
    results += [failed("FL05", field="Notes"), failed("FL02", message="empty")]
    output = top_issues(results)
    assert len(output["issues"]) == MAX_ISSUES
    assert output["not_shown"] == ["SF08 Invalid date (Error)", "FL05 Non-OED column (Warning)"]


def test_singular_and_plural_wording():
    [issue] = top_issues([failed("SF04", "BuildingTIV", row=3, value="x")])["issues"]
    assert issue["what"].startswith("1 value in 1 row: BuildingTIV (row 3).")


# ---- patterns
def test_patterns_for_the_row_errors_file(tmp_path):
    texts = [p["text"] for p in tool(tmp_path, "loc_row_errors.csv", "get_patterns")["patterns"]]
    assert texts[0] == (
        "BuildingTIV fails more than one rule: SF04 Wrong data type (row 5) "
        "and SF05 Outside OED valid range (row 11)."
    )
    assert "SF04 Wrong data type fails in 4 different fields: BuildingTIV, ContentsTIV, OtherTIV, YearBuilt." in texts
    assert not any(t.startswith("Row ") for t in texts)  # one planted error per row


def test_no_patterns_in_a_clean_file(tmp_path):
    assert tool(tmp_path, "loc_clean.csv", "get_patterns") == {"patterns": [], "not_listed": 0}


def test_a_row_that_fails_several_rules():
    results = [failed("SF04", "BuildingTIV", row=7), failed("SF08", "LocInceptionDate", row=7)]
    texts = [p["text"] for p in patterns(results)["patterns"]]
    assert texts == ["Row 7 fails more than one rule: SF04 Wrong data type and SF08 Invalid date."]


def test_a_rule_in_two_fields_is_not_a_pattern_but_in_three_is():
    two = [failed("SF04", "A", row=1), failed("SF04", "B", row=2)]
    three = two + [failed("SF04", "C", row=3)]
    assert patterns(two)["patterns"] == []
    assert [p["text"] for p in patterns(three)["patterns"]] == [
        "SF04 Wrong data type fails in 3 different fields: A, B, C."
    ]


def test_patterns_are_cut_at_ten_and_the_rest_counted():
    results = [failed("SF04", "F", row=r) for r in range(1, 3)]
    results += [failed("SF08", "F", row=r) for r in range(1, 3)]  # field F: 1 pattern
    results += [failed("SF04", f"G{i}", row=i) for i in range(20)]  # rows 0..19 fail several...
    results += [failed("SF08", f"H{i}", row=i) for i in range(20)]
    output = patterns(results)
    assert len(output["patterns"]) == 10
    assert output["not_listed"] > 0


# ---- the verdict
VERDICTS = {
    "loc_clean.csv": ("yes", None),
    "loc_blank_optional.csv": ("yes", None),
    "loc_blank_lines_at_end.csv": ("yes", None),
    "loc_utf8_bom.csv": ("yes", None),
    "loc_row_errors.csv": ("not yet", "SF04 Wrong data type"),
    "loc_null_and_na.csv": ("not yet", "SF02 Required value blank"),
    "loc_fl02_header_only.csv": ("no", "FL02 Empty file"),
    "loc_fl04_duplicate_column.csv": ("no", "FL04 Duplicate column"),
    "loc_fl04_exact_duplicate_column.csv": ("no", "FL04 Duplicate column"),
    "loc_sf01_missing_column.csv": ("no", "SF01 Required column missing"),
    "loc_sf01_missing_countrycode.csv": ("no", "SF01 Required column missing"),
    "loc_blank_line_between_rows.csv": ("no", "FL01 File cannot be parsed"),
    "loc_fl01_bad_encoding.csv": ("no", "FL01 File cannot be parsed"),
    "loc_fl01_broken_quoting.csv": ("no", "FL01 File cannot be parsed"),
    "loc_fl01_ragged_rows.csv": ("no", "FL01 File cannot be parsed"),
    "loc_fl01_semicolon.csv": ("no", "FL01 File cannot be parsed"),
    "loc_fl01_utf16.csv": ("no", "FL01 File cannot be parsed"),
    "loc_fl01_utf16_no_bom.csv": ("no", "FL01 File cannot be parsed"),
}


def test_every_test_file_has_an_expected_verdict():
    assert sorted(VERDICTS) == ALL_FILES


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_verdict_for_every_test_file(tmp_path, file_name):
    output = tool(tmp_path, file_name, "get_verdict")
    assert (output["verdict"], output["biggest_blocker"]) == VERDICTS[file_name]
    assert len(output["lines"]) == 3


def test_verdict_lines_for_the_row_errors_file(tmp_path):
    assert tool(tmp_path, "loc_row_errors.csv", "get_verdict")["lines"] == [
        "Not yet.",
        "Biggest blocker: SF04 Wrong data type, which affects 4 rows.",
        "Checks not run: SF05 Outside OED valid range on 4 values in BuildingTIV, ContentsTIV, "
        "OtherTIV, YearBuilt (blocked by SF04 Wrong data type).",
    ]


def test_verdict_lines_when_the_whole_file_is_stopped(tmp_path):
    lines = tool(tmp_path, "loc_fl01_ragged_rows.csv", "get_verdict")["lines"]
    assert lines[:2] == ["No.", "Biggest blocker: FL01 File cannot be parsed."]
    assert lines[2].startswith("Checks not run: FL02 Empty file, FL04 Duplicate column,")
    assert lines[2].endswith("(blocked by FL01 File cannot be parsed).")


def test_verdict_lines_for_a_clean_file(tmp_path):
    assert tool(tmp_path, "loc_clean.csv", "get_verdict")["lines"] == [
        "Yes. This means the file passed the checks. It does not mean the data is correct.",
        "Biggest blocker: None.",
        "Checks not run: None.",
    ]


def test_verdict_rule():
    """No if a Blocking rule failed, else Not yet if an Error rule failed, else Yes."""
    assert verdict([failed("FL05", "Notes")])["verdict"] == "yes"  # a Warning alone
    assert verdict([failed("FL05", "Notes"), failed("SF08", "D", row=1)])["verdict"] == "not yet"
    both = [failed("SF08", "D", row=1), failed("SF01", "CountryCode")]
    assert verdict(both)["verdict"] == "no"
    assert verdict(both)["biggest_blocker"] == "SF01 Required column missing"


def test_biggest_blocker_is_the_error_rule_in_most_rows_and_a_tie_goes_to_the_first_rule():
    results = [failed("SF08", "D", row=1), failed("SF08", "D", row=2), failed("SF02", "N", row=1)]
    assert verdict(results)["biggest_blocker"] == "SF08 Invalid date"
    tie = [failed("SF08", "D", row=1), failed("SF02", "N", row=1)]
    assert verdict(tie)["biggest_blocker"] == "SF02 Required value blank"


def test_verdict_agrees_with_the_summary_for_every_file():
    for file_name in ALL_FILES:
        results = run_file(file_name)
        severities = {RULES[r.rule_id].severity for r in results if r.result == FAILED}
        expected = "no" if "Blocking" in severities else "not yet" if "Error" in severities else "yes"
        assert verdict(results)["verdict"] == expected
