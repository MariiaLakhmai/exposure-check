"""API mode, with fake API responses. No request ever leaves this computer."""

import json

import anthropic
import httpx2
import pytest
from agent_helpers import toolbox_for

from exposure_check.agent import (
    AgentError,
    answer_question,
    api_mode,
    load_settings,
    write_report,
)
from exposure_check.agent.prompts import SYSTEM
from exposure_check.agent.tools import DEFINITIONS

FAKE_KEY = "fake-key-for-tests"


def message(content, stop_reason):
    return {
        "id": "msg_fake",
        "type": "message",
        "role": "assistant",
        "model": "claude-sonnet-5-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


def text(words):
    return message([{"type": "text", "text": words}], "end_turn")


def tool_use(*calls):
    blocks = [
        {"type": "tool_use", "id": f"toolu_{i}", "name": name, "input": arguments}
        for i, (name, arguments) in enumerate(calls)
    ]
    thinking = {"type": "thinking", "thinking": "", "signature": "fake-signature"}
    return message([thinking, *blocks], "tool_use")


@pytest.fixture
def toolbox(tmp_path, monkeypatch):
    monkeypatch.setenv("AI_MODE", "api")
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    return toolbox_for(tmp_path, "loc_row_errors.csv")


def fake_api(monkeypatch, *responses, status=200):
    """Replace the network with these responses. Returns the requests that were sent."""
    sent = []
    waiting = list(responses)

    def handle(request):
        sent.append((request, json.loads(request.content)))
        body = waiting.pop(0) if status == 200 else {"type": "error", "error": {}}
        return httpx2.Response(status, json=body)

    def client(api_key):
        transport = httpx2.MockTransport(handle)
        return anthropic.Anthropic(
            api_key=api_key,
            max_retries=0,
            http_client=anthropic.DefaultHttpxClient(transport=transport),
        )

    monkeypatch.setattr(api_mode, "new_client", client)
    return sent


def test_runs_the_tools_claude_asks_for_and_returns_its_reply(toolbox, monkeypatch):
    sent = fake_api(
        monkeypatch,
        tool_use(("get_summary", {}), ("get_failed_rows", {"rule_id": "SF04"})),
        text("SF04 failed in rows 5, 6, 7 and 8."),
    )
    answer = answer_question(toolbox, "Which rows?", load_settings()).text
    assert answer == "SF04 Wrong data type failed in rows 5, 6, 7 and 8."
    assert [c["tool"] for c in toolbox.calls] == ["get_summary", "get_failed_rows"]

    first, second = sent[0][1], sent[1][1]
    assert first["messages"] == [{"role": "user", "content": "Which rows?"}]
    # Claude's turn goes back unchanged, then every tool result in one message.
    assistant, results = second["messages"][1:]
    assert [b["type"] for b in assistant["content"]] == ["thinking", "tool_use", "tool_use"]
    assert assistant["content"][0]["signature"] == "fake-signature"
    assert [r["tool_use_id"] for r in results["content"]] == ["toolu_0", "toolu_1"]
    assert json.loads(results["content"][1]["content"])["failed_count"] == 4


def test_the_report_is_built_by_code_with_the_insights_claude_wrote(toolbox, monkeypatch):
    fake_api(
        monkeypatch,
        tool_use(("get_top_issues", {})),
        text("Issue 1\nPossible root cause: A faked insight.\nNext: None"),
    )
    report = write_report(toolbox, load_settings()).text
    assert "AI insight: A faked insight." in report
    assert "AI insight: None." in report
    assert report.startswith("Top issues\n1. SF04 Wrong data type (Error)")
    assert report.endswith("(blocked by SF04 Wrong data type).")


def test_sends_the_same_tools_and_instructions_as_pro_mode(toolbox, monkeypatch):
    sent = fake_api(monkeypatch, text("Fine."))
    write_report(toolbox, load_settings())
    request, body = sent[0]
    assert body["tools"] == DEFINITIONS
    assert body["system"] == SYSTEM
    assert body["model"] == "claude-sonnet-5-5"
    assert body["fallbacks"] == "default"
    assert any(FAKE_KEY in value for value in request.headers.values())  # our key is used


def test_model_comes_from_the_settings(toolbox, monkeypatch):
    monkeypatch.setenv("AI_MODEL", "claude-haiku-5-5")
    sent = fake_api(monkeypatch, text("Fine."))
    write_report(toolbox, load_settings())
    assert sent[0][1]["model"] == "claude-haiku-5-5"
    assert "fallbacks" not in sent[0][1]


def test_a_wrong_tool_call_is_reported_back_to_claude(toolbox, monkeypatch):
    sent = fake_api(monkeypatch, tool_use(("get_failed_rows", {"rule_id": "XX"})), text("Ok."))
    write_report(toolbox, load_settings())
    assert sent[1][1]["messages"][-1]["content"][0]["is_error"] is True


def test_needs_a_key(toolbox, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    with pytest.raises(AgentError, match="needs ANTHROPIC_API_KEY"):
        write_report(toolbox, load_settings())


@pytest.mark.parametrize(
    "status, reason",
    [(401, "not accepted"), (404, "model was not found"), (429, "usage limit"), (500, "500")],
)
def test_api_errors_are_explained(toolbox, monkeypatch, status, reason):
    fake_api(monkeypatch, status=status)
    with pytest.raises(AgentError, match=reason):
        write_report(toolbox, load_settings())


@pytest.mark.parametrize(
    "response, reason",
    [
        (message([], "refusal"), "declined"),
        (message([{"type": "text", "text": "Half"}], "max_tokens"), "cut off"),
        (message([], "end_turn"), "empty"),
    ],
)
def test_unusable_replies_are_explained(toolbox, monkeypatch, response, reason):
    fake_api(monkeypatch, response)
    with pytest.raises(AgentError, match=reason):
        write_report(toolbox, load_settings())


def test_stops_if_claude_never_finishes(toolbox, monkeypatch):
    fake_api(monkeypatch, *[tool_use(("get_summary", {}))] * api_mode.MAX_TURNS)
    with pytest.raises(AgentError, match="too many steps"):
        write_report(toolbox, load_settings())


def test_model_is_the_one_named_in_the_response(toolbox, monkeypatch):
    # As when a fallback model replies in place of the one asked for.
    fake_api(monkeypatch, {**text("Fine."), "model": "claude-model-that-replied"})
    assert write_report(toolbox, load_settings()).model == "claude-model-that-replied"
