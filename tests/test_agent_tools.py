"""The agent's tools (section 10 of the requirements)."""

import json

import pytest
from agent_helpers import toolbox_for
from helpers import ALL_FILES, rule_names, run_file

from exposure_check.agent.tools import DEFINITIONS, ToolError
from exposure_check.results import FAILED, NOT_RUN, summarise
from exposure_check.rules import RULES


def call(toolbox, name, **arguments):
    return json.loads(toolbox.call(name, arguments))


def test_the_summary_for_the_agent_has_none_of_the_fields_added_for_the_screen(tmp_path):
    rules = call(toolbox_for(tmp_path, "loc_row_errors.csv"), "get_summary")["rules"]
    for rule in rules:
        assert set(rule) == {"rule_id", "rule_name", "result", "severity", "counts", "messages"}


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_summary_matches_the_checks(tmp_path, file_name):
    summary = call(toolbox_for(tmp_path, file_name), "get_summary")
    expected = summarise(run_file(file_name))
    assert [(r["rule_id"], r["result"], r["counts"]) for r in summary["rules"]] == [
        (r.rule_id, r.result, r.counts) for r in expected
    ]
    assert {r["rule_id"]: r["rule_name"] for r in summary["rules"]} == rule_names()
    assert summary["totals"]["failed_findings"] == sum(r.counts[FAILED] for r in expected)
    assert summary["totals"]["rules_failed"] == sum(r.result == FAILED for r in expected)


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_failed_rows_match_the_checks(tmp_path, file_name):
    toolbox = toolbox_for(tmp_path, file_name)
    results = run_file(file_name)
    for rule_id in RULES:
        output = call(toolbox, "get_failed_rows", rule_id=rule_id)
        mine = [r for r in results if r.rule_id == rule_id]
        assert [(x["row"], x["value"]) for x in output["failed"]] == [
            (r.row, r.value) for r in mine if r.result == FAILED
        ]
        assert output["not_run_count"] == sum(r.result == NOT_RUN for r in mine)


def test_failures_by_field_puts_the_worst_field_first(tmp_path):
    output = call(toolbox_for(tmp_path, "loc_row_errors.csv"), "get_failures_by_field")
    counts = [f["failures"] for f in output["fields"]]
    assert counts == sorted(counts, reverse=True)
    building = next(f for f in output["fields"] if f["field"] == "BuildingTIV")
    assert building["rows"] == [5, 11]
    assert building["rules"] == ["SF04 Wrong data type", "SF05 Outside OED valid range"]


def test_counts_how_many_fields_have_each_number_of_failures(tmp_path):
    output = call(toolbox_for(tmp_path, "loc_row_errors.csv"), "get_failures_by_field")
    assert output["fields_with_failures"] == 16
    assert output["number_of_fields_by_failure_count"] == [
        {"failures_each": 2, "number_of_fields": 2},
        {"failures_each": 1, "number_of_fields": 14},
    ]


def test_rule_definition_comes_from_the_requirements(tmp_path):
    output = call(toolbox_for(tmp_path, "loc_clean.csv"), "get_rule_definition", rule_id="SF05")
    assert output["rule_name"] == "Outside OED valid range"
    assert output["business_rule"] == RULES["SF05"].business_rule
    assert output["depends_on"] == ["SF04 Wrong data type"]


def test_every_call_is_remembered_with_its_input_and_output(tmp_path):
    toolbox = toolbox_for(tmp_path, "loc_clean.csv")
    output = call(toolbox, "get_failed_rows", rule_id="SF04")
    assert toolbox.calls == [
        {"tool": "get_failed_rows", "input": {"rule_id": "SF04"}, "output": output}
    ]


@pytest.mark.parametrize(
    "name, arguments",
    [("delete_everything", {}), ("get_failed_rows", {"rule_id": "XX99"})],
)
def test_wrong_calls_are_refused_and_remembered(tmp_path, name, arguments):
    toolbox = toolbox_for(tmp_path, "loc_clean.csv")
    with pytest.raises(ToolError):
        toolbox.call(name, arguments)
    assert toolbox.calls[0]["error"]


def test_the_tools_cannot_change_anything(tmp_path):
    assert all(d["name"].startswith("get_") for d in DEFINITIONS)
