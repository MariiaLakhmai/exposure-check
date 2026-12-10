"""Mock mode, and the "done when" of step 4: for a fixed set of questions, every number
matches a tool result and the right rule IDs are cited."""

import re

import pytest
from agent_helpers import toolbox_for
from agent_questions import QUESTIONS
from helpers import ALL_FILES, rule_names

from exposure_check.agent import answer_question, load_settings, write_report
from exposure_check.agent.output_checks import (
    RULE_ID,
    add_rule_names,
    unverified_numbers,
)
from exposure_check.agent.prompts import CANNOT_BE_DETERMINED


def cites(text: str, rule_id: str) -> bool:
    """The ID with its name: "SF04 Wrong data type" or "SF04 (Wrong data type)"."""
    name = re.escape(rule_names()[rule_id])
    return re.search(rf"{rule_id} \(?{name}", text) is not None


@pytest.mark.parametrize("file_name, question, rule_ids", QUESTIONS)
def test_fixed_questions(tmp_path, file_name, question, rule_ids):
    toolbox = toolbox_for(tmp_path, file_name)
    answer = answer_question(toolbox, question, load_settings()).text

    assert unverified_numbers(answer, toolbox.calls, question) == []
    if not rule_ids:
        assert CANNOT_BE_DETERMINED in answer
        return
    for rule_id in rule_ids:
        assert cites(answer, rule_id), f"{rule_id} and its name are not in: {answer}"


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_report_on_every_file(tmp_path, file_name):
    toolbox = toolbox_for(tmp_path, file_name)
    report = write_report(toolbox, load_settings()).text

    assert report.startswith("MOCK REPORT.")
    assert unverified_numbers(report, toolbox.calls) == []
    for rule_id in RULE_ID.findall(report):
        assert cites(report, rule_id)
    assert add_rule_names(report) == report
