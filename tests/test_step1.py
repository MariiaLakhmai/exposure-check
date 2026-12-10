"""Step 1 as a whole: the results table, and the "done when" in section 13."""

import re
from dataclasses import fields

import pytest
from helpers import (
    ALL_FILES,
    ANSWER_KEY,
    TESTDATA,
    expected_by_file,
    planted_errors,
    run_file,
)

from exposure_check import main
from exposure_check.results import FAILED, Result
from exposure_check.rules import RULES


def test_every_test_file_is_in_the_answer_key():
    assert sorted(expected_by_file()) == ALL_FILES
    for expected in expected_by_file().values():
        assert list(expected) == list(RULES)


def test_results_table_has_the_columns_in_section_5():
    assert [f.name for f in fields(Result)] == [
        "file", "rule_id", "field", "row", "line",
        "result", "severity", "blocked_by", "value", "message",
    ]  # fmt: skip


def test_clean_file_has_no_failures():
    results = run_file("loc_clean.csv")
    assert {r.rule_id for r in results} == set(RULES)
    assert {r.result for r in results} == {"Passed"}


def test_row_level_findings_are_exactly_the_planted_errors():
    found = {
        (name, r.row, r.field, r.rule_id)
        for name in ALL_FILES
        for r in run_file(name)
        if r.result == FAILED and r.rule_id.startswith("SF") and r.row is not None
    }
    assert found == planted_errors()


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_same_file_gives_same_results(file_name):
    assert run_file(file_name) == run_file(file_name)


def test_command_prints_one_line_per_rule(capsys):
    main([str(TESTDATA / "loc_row_errors.csv")])
    lines = capsys.readouterr().out.splitlines()
    for rule_id in RULES:
        assert sum(line.startswith(f"{rule_id} ") for line in lines) == 1
    assert any(line.startswith("SF05 ") and "Failed" in line for line in lines)


def test_blank_optional_values_are_not_applicable():
    table = r"^\| (\S+\.csv) \| (\d+) \| ([A-Za-z]+) \| (SF\w+(?:, SF\w+)*) \|$"
    expected = {
        (name, int(row), field, rule)
        for name, row, field, rules in re.findall(table, ANSWER_KEY, re.MULTILINE)
        for rule in rules.split(", ")
    }
    found = {
        ("loc_blank_optional.csv", r.row, r.field, r.rule_id)
        for r in run_file("loc_blank_optional.csv")
        if r.result == "Not applicable"
    }
    assert expected
    assert found == expected


def test_not_run_messages_match_the_answer_key():
    section = ANSWER_KEY.split("### Expected Not run messages")[1].split("\n### ")[0]
    expected = re.findall(r"^\| (\S+\.csv) \| (\w+) \| (.+) \|$", section, re.MULTILINE)
    assert expected
    for file_name, rule_id, message in expected:
        found = {
            r.message
            for r in run_file(file_name)
            if r.rule_id == rule_id and r.result == "Not run"
        }
        assert found == {message}
