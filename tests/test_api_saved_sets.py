"""GET /oed-sets lists the saved checks for the sidebar (sections 7 and 9)."""

from helpers import run_file, upload_sample
from sqlalchemy import select
from sqlalchemy.orm import Session

from exposure_check import agent, api
from exposure_check.db import AgentReport, OedSet, save_upload


def set_time(app, oed_set_id, uploaded_at):
    with Session(app.state.engine) as session:
        session.get(OedSet, oed_set_id).uploaded_at = uploaded_at
        session.commit()


def add_attempt(app, oed_set_id, status):
    with Session(app.state.engine) as session:
        session.add(
            AgentReport(
                oed_set_id=oed_set_id,
                status=status,
                report="A report." if status == "ready" else "",
                failure_reason="" if status == "ready" else "The usage limit is reached.",
                tool_calls=[],
                model="mock",
            )
        )
        session.commit()


def save_without_report(app, file_name="a.csv", results=None, row_count=3):
    with Session(app.state.engine) as session:
        results = run_file("loc_clean.csv") if results is None else results
        return save_upload(session, file_name, "hash", row_count, results).oed_set_id


def test_nothing_saved_gives_an_empty_list(client):
    assert client.get("/oed-sets").json() == []


def test_lists_the_set_with_its_file(client):
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    [saved] = client.get("/oed-sets").json()
    assert saved["oed_set_id"] == oed_set_id
    assert saved["uploaded_at"].endswith("+00:00")  # UTC
    [file] = saved["files"]
    assert (file["file_type"], file["file_name"]) == ("Location", "loc_row_errors.csv")
    assert file["row_count"] == 20
    assert file["oed_file_id"]


def test_a_file_that_could_not_be_read_has_no_row_count(client):
    upload_sample(client, "loc_fl01_ragged_rows.csv")
    assert client.get("/oed-sets").json()[0]["files"][0]["row_count"] is None


def test_newest_first(app, client):
    first = upload_sample(client, "loc_clean.csv")
    second = upload_sample(client, "loc_row_errors.csv")
    third = upload_sample(client, "loc_utf8_bom.csv")
    set_time(app, first, "2026-12-13T21:00:00+00:00")
    set_time(app, second, "2026-12-13T22:00:00+00:00")
    set_time(app, third, "2026-12-12T09:00:00+00:00")
    assert [s["oed_set_id"] for s in client.get("/oed-sets").json()] == [second, first, third]


def test_sets_with_the_same_time_are_newest_id_first(app, client):
    first = upload_sample(client, "loc_clean.csv")
    second = upload_sample(client, "loc_clean.csv")
    for oed_set_id in (first, second):
        set_time(app, oed_set_id, "2026-12-13T21:00:00+00:00")
    assert [s["oed_set_id"] for s in client.get("/oed-sets").json()] == [second, first]


def test_a_set_whose_report_is_pending_is_not_listed(app, client):
    save_without_report(app)
    assert client.get("/oed-sets").json() == []


def test_a_set_whose_report_failed_is_not_listed(client, monkeypatch):
    def fails(*_):
        raise agent.AgentError("The usage limit is reached.")

    monkeypatch.setattr(agent, "write_report", fails)
    upload_sample(client, "loc_row_errors.csv")
    assert client.get("/oed-sets").json() == []


def test_the_latest_attempt_decides(app, client):
    oed_set_id = save_without_report(app)
    add_attempt(app, oed_set_id, "failed")
    assert client.get("/oed-sets").json() == []
    add_attempt(app, oed_set_id, "ready")  # Try again worked
    assert [s["oed_set_id"] for s in client.get("/oed-sets").json()] == [oed_set_id]
    add_attempt(app, oed_set_id, "failed")  # a later attempt failed
    assert client.get("/oed-sets").json() == []


def test_a_set_without_saved_check_results_is_not_listed(app, client):
    oed_set_id = save_without_report(app, results=[])
    add_attempt(app, oed_set_id, "ready")
    assert client.get("/oed-sets").json() == []


def test_a_set_is_listed_once_even_with_several_ready_attempts(app, client):
    oed_set_id = upload_sample(client, "loc_clean.csv")
    add_attempt(app, oed_set_id, "ready")
    assert len(client.get("/oed-sets").json()) == 1


def test_listing_runs_no_checks_calls_no_agent_and_changes_nothing(app, client, monkeypatch):
    upload_sample(client, "loc_row_errors.csv")

    def not_allowed(*_, **__):
        raise AssertionError("Listing the saved checks must not run checks or the agent.")

    monkeypatch.setattr(api, "run_checks", not_allowed)
    monkeypatch.setattr(agent, "write_report", not_allowed)
    monkeypatch.setattr(agent, "answer_question", not_allowed)
    with Session(app.state.engine) as session:
        before = session.scalars(select(AgentReport.agent_report_id)).all()
    assert len(client.get("/oed-sets").json()) == 1
    with Session(app.state.engine) as session:
        assert session.scalars(select(AgentReport.agent_report_id)).all() == before


def test_a_saved_sets_results_and_report_can_be_read_again(client):
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    saved_id = client.get("/oed-sets").json()[0]["oed_set_id"]
    assert saved_id == oed_set_id
    assert client.get(f"/oed-sets/{saved_id}/check-results").status_code == 200
    assert client.get(f"/oed-sets/{saved_id}/report").json()["status"] == "ready"
