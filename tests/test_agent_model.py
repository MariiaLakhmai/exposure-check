"""Section 10: a saved report records the model that wrote it; an answer shows its model. Mock mode."""

from helpers import upload_sample
from sqlalchemy import select
from sqlalchemy.orm import Session

from exposure_check import agent
from exposure_check.db import AgentReport


def models(app):
    with Session(app.state.engine) as session:
        return [
            (e.status, e.model)
            for e in session.scalars(select(AgentReport).order_by(AgentReport.agent_report_id))
        ]


def test_the_report_records_the_model_and_the_answer_shows_it(app, client, monkeypatch):
    # A mock reply names itself "mock", whatever AI_MODEL says.
    monkeypatch.setenv("AI_MODEL", "claude-sonnet-5-5")
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    answer = client.post(f"/oed-sets/{oed_set_id}/questions", json={"question": "SF04?"}).json()

    assert client.get(f"/oed-sets/{oed_set_id}/report").json()["model"] == "mock"
    assert answer["model"] == "mock"
    assert models(app) == [("ready", "mock")]  # the answer is not saved


def test_a_failure_records_no_model(app, client, monkeypatch):
    def fail(*_):
        raise agent.AgentError("No.")

    monkeypatch.setattr(agent, "write_report", fail)
    upload_sample(client, "loc_row_errors.csv")
    assert models(app) == [("failed", None)]
