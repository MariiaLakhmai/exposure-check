"""Pro mode, with a fake in place of Claude. No test calls the real thing."""

import asyncio
import json

import pytest
from agent_helpers import toolbox_for
from claude_agent_sdk import AssistantMessage, CLINotFoundError, ResultMessage

from exposure_check.agent import (
    AgentError,
    answer_question,
    load_settings,
    pro,
    write_report,
)
from exposure_check.agent import format_problems, unverified_numbers
from exposure_check.agent.prompts import REPORT_REQUEST, SYSTEM


def result(text, is_error=False):
    return ResultMessage(
        subtype="success",
        duration_ms=1,
        duration_api_ms=1,
        is_error=is_error,
        num_turns=1,
        session_id="fake",
        result=text,
    )


# What a fake Claude sends back for loc_row_errors.csv: its insights for the five top issues.
INSIGHTS = "\n".join(
    line
    for n in range(1, 6)
    for line in (
        f"Issue {n}",
        f"Possible root cause: Insight {n}a.",
        f"Possible impact: Insight {n}b.",
        f"Next: Insight {n}c.",
    )
)


# ...and its summary of the whole file.
SUMMARY = """Summary
Main root causes:
- Values in number fields look hand-typed or exported with formatting. [SF04, SF08]
- Some codes may be local rather than OED codes. [SF07a]
Overall impact:
- Rows with unreadable values cannot be used as written. [SF04, SF05]
Next steps:
- Ask the sender for a re-export. [SF04]
- Ask the sender for the missing values. [SF02]"""
FULL_REPLY = f"{INSIGHTS}\n{SUMMARY}"


@pytest.fixture
def toolbox(tmp_path, monkeypatch):
    monkeypatch.setenv("AI_MODE", "pro")
    return toolbox_for(tmp_path, "loc_row_errors.csv")


def fake_claude(monkeypatch, *messages, raises=None):
    """Replace Claude with one that sends these messages. Returns what it was asked."""
    asked = {}

    async def query(*, prompt, options):
        asked.update(prompt=prompt, options=options)
        for message in messages:
            yield message
        if raises:
            raise raises

    monkeypatch.setattr(pro, "query", query)
    return asked


def test_the_report_is_built_by_code_with_claudes_insights_added(toolbox, monkeypatch):
    fake_claude(monkeypatch, result(FULL_REPLY))
    text = write_report(toolbox, load_settings()).text
    assert text.startswith("Top issues\n1. SF04 Wrong data type (Error)\n   What: 4 values in 4 rows")
    assert "Possible root cause: The values were exported with formatting, or typed by hand. AI insight: Insight 1a." in text
    assert "   Next: Ask the sender to supply the missing values from their source system. AI insight: Insight 3c." in text
    assert text.endswith("(blocked by SF04 Wrong data type).")
    assert "MOCK" not in text
    assert "\nSummary\nMain root causes:\n- Values in number fields look hand-typed" in text
    assert "[SF04, SF08]" in text  # the IDs in brackets stay bare, with no names
    assert format_problems(text, toolbox.calls) == []
    assert unverified_numbers(text, toolbox.calls) == []


def test_an_insight_claude_leaves_out_is_marked_and_reported(toolbox, monkeypatch):
    fake_claude(monkeypatch, result("Issue 1\nPossible root cause: Only this.\nNext: None"))
    text = write_report(toolbox, load_settings()).text
    assert "AI insight: Only this." in text
    assert "AI insight: None." in text  # Claude wrote None
    assert "AI insight: (missing)" in text
    assert "Issue 1 has no AI insight under 'Possible impact'." in format_problems(text, toolbox.calls)


def test_a_number_in_an_insight_that_no_tool_returned_is_flagged(toolbox, monkeypatch):
    fake_claude(monkeypatch, result("Issue 1\nPossible impact: About 4321987 pounds."))
    text = write_report(toolbox, load_settings()).text
    assert unverified_numbers(text, toolbox.calls) == ["4321987"]


def test_rule_names_are_added_to_ids_in_an_insight(toolbox, monkeypatch):
    fake_claude(monkeypatch, result("Issue 1\nNext: Fix SF05 first."))
    assert "Fix SF05 Outside OED valid range first." in write_report(toolbox, load_settings()).text


def test_sends_the_report_request_or_the_question(toolbox, monkeypatch):
    asked = fake_claude(monkeypatch, result("Fine."))
    write_report(toolbox, load_settings())
    assert asked["prompt"] == REPORT_REQUEST
    answer_question(toolbox, "Why?", load_settings())
    assert asked["prompt"] == "Why?"


def test_claude_gets_only_our_tools(toolbox, monkeypatch):
    asked = fake_claude(monkeypatch, result("Fine."))
    write_report(toolbox, load_settings())
    options = asked["options"]
    assert options.tools == []  # no files, Terminal or web
    assert options.setting_sources == []
    assert options.strict_mcp_config is True
    assert options.permission_mode == "dontAsk"
    assert list(options.mcp_servers) == ["checks"]
    assert options.allowed_tools == [
        "mcp__checks__get_summary",
        "mcp__checks__get_failures_by_field",
        "mcp__checks__get_failed_rows",
        "mcp__checks__get_top_issues",
        "mcp__checks__get_patterns",
        "mcp__checks__get_verdict",
        "mcp__checks__get_rule_definition",
    ]
    assert options.system_prompt == SYSTEM
    assert options.extra_args == {"no-session-persistence": None}  # no session saved to disk
    assert options.model == "claude-sonnet-5-5"


def test_tools_read_the_results_and_are_remembered(toolbox):
    tools = {t.name: t for t in pro.sdk_tools(toolbox)}
    reply = asyncio.run(tools["get_failed_rows"].handler({"rule_id": "SF04"}))
    assert json.loads(reply["content"][0]["text"])["failed_count"] == 4
    wrong = asyncio.run(tools["get_failed_rows"].handler({"rule_id": "XX"}))
    assert wrong["is_error"] is True
    assert [c["tool"] for c in toolbox.calls] == ["get_failed_rows", "get_failed_rows"]


@pytest.mark.parametrize("where", ["terminal", "env file"])
def test_refuses_to_run_if_an_api_key_is_set(toolbox, monkeypatch, tmp_path, where):
    if where == "terminal":
        monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    else:
        (tmp_path / "no.env").write_text("ANTHROPIC_API_KEY=not-a-real-key\n")
    asked = fake_claude(monkeypatch, result("Fine."))
    with pytest.raises(AgentError, match="ANTHROPIC_API_KEY is set"):
        write_report(toolbox, load_settings())
    assert asked == {}  # Claude was never started


def test_usage_limit_is_explained(toolbox, monkeypatch):
    fake_claude(
        monkeypatch,
        AssistantMessage(content=[], model="fake", error="rate_limit"),
        result("Limit resets at 5pm", is_error=True),
    )
    with pytest.raises(AgentError) as failure:
        write_report(toolbox, load_settings())
    assert str(failure.value) == (
        "The usage limit of your Claude plan is reached. Try again after it resets. "
        'Claude said: "Limit resets at 5pm"'
    )


def test_not_signed_in_is_explained(toolbox, monkeypatch):
    fake_claude(monkeypatch, AssistantMessage(content=[], model="f", error="authentication_failed"))
    with pytest.raises(AgentError, match="not signed in"):
        write_report(toolbox, load_settings())


def test_missing_claude_code_is_explained(toolbox, monkeypatch):
    fake_claude(monkeypatch, raises=CLINotFoundError())
    with pytest.raises(AgentError, match="Claude Code was not found"):
        write_report(toolbox, load_settings())


def test_works_from_inside_the_web_server(client, monkeypatch):
    """The backend calls the agent from a worker thread; the fake checks that path."""
    monkeypatch.setenv("AI_MODE", "pro")
    fake_claude(monkeypatch, result(FULL_REPLY))
    upload = client.post("/oed-sets", data={"sample": "loc_row_errors.csv"}).json()
    report = client.get(f"/oed-sets/{upload['oed_set_id']}/report").json()
    assert (report["status"], report["mode"]) == ("ready", "pro")
    assert "AI insight: Insight 1a." in report["report"]
    assert report["format_problems"] == []
    assert report["unverified_numbers"] == []


def test_model_is_the_one_named_in_claudes_message(toolbox, monkeypatch):
    # Different from the setting, to show that the setting is not what gets recorded.
    fake_claude(
        monkeypatch,
        AssistantMessage(content=[], model="claude-model-that-replied"),
        result("Fine."),
    )
    assert load_settings().model == "claude-sonnet-5-5"
    assert write_report(toolbox, load_settings()).model == "claude-model-that-replied"


def test_model_is_left_empty_if_claude_does_not_name_one(toolbox, monkeypatch):
    fake_claude(monkeypatch, result("Fine."))
    assert write_report(toolbox, load_settings()).model == ""
