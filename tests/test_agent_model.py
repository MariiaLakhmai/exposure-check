"""Section 10: every report and answer records the model that wrote it. Mock mode."""

from helpers import upload_sample
from sqlalchemy import select
from sqlalchemy.orm import Session

from exposure_check import agent
from exposure_check.db import AgentLog


def models(app):
    with Session(app.state.engine) as session:
        return [
            (e.kind, e.model)
            for e in session.scalars(select(AgentLog).order_by(AgentLog.agent_log_id))
        ]


def test_report_and_answer_record_the_model(app, client, monkeypatch):
    # A mock reply names itself "mock", whatever AI_MODEL says.
    monkeypatch.setenv("AI_MODEL", "claude-sonnet-5-5")
    upload_id = upload_sample(client, "loc_row_errors.csv")
    answer = client.post(f"/uploads/{upload_id}/questions", json={"question": "SF04?"}).json()

    assert client.get(f"/uploads/{upload_id}/report").json()["model"] == "mock"
    assert answer["model"] == "mock"
    assert models(app) == [("report", "mock"), ("question", "mock")]


def test_a_failure_records_no_model(app, client, monkeypatch):
    def fail(*_):
        raise agent.AgentError("No.")

    monkeypatch.setattr(agent, "write_report", fail)
    upload_sample(client, "loc_row_errors.csv")
    assert models(app) == [("report_failed", None)]
