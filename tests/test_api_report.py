"""The report is written automatically; GET /oed-sets/{oed_set_id}/report returns it."""

import pytest
from helpers import ALL_FILES, upload_sample
from sqlalchemy import select
from sqlalchemy.orm import Session

from exposure_check import agent
from exposure_check.db import AgentReport, save_upload


def saved_reports(app):
    with Session(app.state.engine) as session:
        return session.scalars(select(AgentReport)).all()


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_report_is_written_without_being_asked_for(app, client, file_name):
    oed_set_id = upload_sample(client, file_name)
    [entry] = saved_reports(app)
    assert (entry.oed_set_id, entry.status, entry.failure_reason) == (oed_set_id, "ready", "")
    assert [c["tool"] for c in entry.tool_calls] == [
        "get_top_issues",
        "get_patterns",
        "get_verdict",
        "get_summary",  # code asks for it when it writes the Summary
    ]
    assert all(c["output"] for c in entry.tool_calls)
    assert entry.created_at


def test_returns_the_report_clearly_marked_as_mock(app, client):
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    response = client.get(f"/oed-sets/{oed_set_id}/report")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["mode"] == "mock"
    assert response.json()["report"].startswith("MOCK REPORT.")
    assert response.json()["report"] == saved_reports(app)[0].report


def test_reading_the_report_does_not_write_another(app, client):
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    client.get(f"/oed-sets/{oed_set_id}/report")
    client.get(f"/oed-sets/{oed_set_id}/report")
    assert len(saved_reports(app)) == 1


def test_says_when_the_report_is_not_ready_yet(app, client):
    with Session(app.state.engine) as session:
        oed_set_id = save_upload(session, "a.csv", "hash", 0, []).oed_set_id
    response = client.get(f"/oed-sets/{oed_set_id}/report")
    assert response.json() == {
        "status": "pending",
        "mode": "mock",
        "report": "",
        "reason": "",
        "model": "",
        "unverified_numbers": [],
        "format_problems": [],
    }


def failing_with(error):
    def write_report(toolbox, settings):
        raise error

    return write_report


def test_a_report_that_breaks_the_format_is_shown_with_the_problems(client, monkeypatch):
    monkeypatch.setattr(agent, "write_report", lambda *_: agent.Reply("Just some text.", "mock"))
    upload_id = upload_sample(client, "loc_row_errors.csv")
    report = client.get(f"/oed-sets/{upload_id}/report").json()
    assert (report["status"], report["report"]) == ("ready", "Just some text.")
    assert "The heading 'Top issues' is missing." in report["format_problems"]


def test_a_report_that_follows_the_format_has_no_problems(client):
    upload_id = upload_sample(client, "loc_row_errors.csv")
    assert client.get(f"/oed-sets/{upload_id}/report").json()["format_problems"] == []


def test_failed_report_gives_the_reason(app, client, monkeypatch):
    error = agent.AgentError("The usage limit is reached.")
    monkeypatch.setattr(agent, "write_report", failing_with(error))
    oed_set_id = upload_sample(client, "loc_row_errors.csv")

    assert client.get(f"/oed-sets/{oed_set_id}/report").json() == {
        "status": "failed",
        "mode": "mock",
        "report": "",
        "reason": "The usage limit is reached.",
        "model": "",
        "unverified_numbers": [],
        "format_problems": [],
    }
    [entry] = saved_reports(app)
    assert (entry.status, entry.report, entry.failure_reason) == (
        "failed",
        "",
        "The usage limit is reached.",
    )


def test_unexpected_error_fails_the_report_without_showing_internals(client, monkeypatch):
    monkeypatch.setattr(agent, "write_report", failing_with(RuntimeError("secret detail")))
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    report = client.get(f"/oed-sets/{oed_set_id}/report").json()
    assert report["status"] == "failed"
    assert report["reason"].startswith("Unexpected error.")
    assert "secret detail" not in report["reason"]


def test_rule_results_still_show_when_the_report_fails(client, monkeypatch):
    monkeypatch.setattr(agent, "write_report", failing_with(agent.AgentError("No.")))
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    assert len(client.get(f"/oed-sets/{oed_set_id}/check-results").json()) == 10


def test_trying_again_writes_the_report(client, monkeypatch):
    with monkeypatch.context() as broken:
        broken.setattr(agent, "write_report", failing_with(agent.AgentError("No.")))
        oed_set_id = upload_sample(client, "loc_row_errors.csv")

    response = client.post(f"/oed-sets/{oed_set_id}/report")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert client.get(f"/oed-sets/{oed_set_id}/report").json() == response.json()


def test_trying_again_can_fail_again_with_a_new_reason(client, monkeypatch):
    monkeypatch.setattr(agent, "write_report", failing_with(agent.AgentError("One.")))
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    monkeypatch.setattr(agent, "write_report", failing_with(agent.AgentError("Two.")))
    response = client.post(f"/oed-sets/{oed_set_id}/report")
    assert (response.json()["status"], response.json()["reason"]) == ("failed", "Two.")


def test_cannot_try_again_when_the_report_has_not_failed(app, client):
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    assert client.post(f"/oed-sets/{oed_set_id}/report").status_code == 409
    assert len(saved_reports(app)) == 1


@pytest.mark.parametrize("method", ["get", "post"])
def test_unknown_upload_is_not_found(client, method):
    assert getattr(client, method)("/oed-sets/999/report").status_code == 404
