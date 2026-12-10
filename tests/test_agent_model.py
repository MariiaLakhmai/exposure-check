"""Section 10: every report and answer records the model that wrote it. Mock mode."""

from helpers import upload_sample
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import Session

from exposure_check import agent
from exposure_check.db import AgentLog, open_database


def models(app):
    with Session(app.state.engine) as session:
        return [(e.kind, e.model) for e in session.scalars(select(AgentLog).order_by(AgentLog.id))]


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


def test_an_older_database_gets_the_column_and_keeps_its_entries(tmp_path):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    old = create_engine(url)
    with old.begin() as connection:  # agent_log as it was before the model column
        connection.execute(
            text(
                "CREATE TABLE agent_log (id INTEGER PRIMARY KEY, upload_id INTEGER NOT NULL, "
                "kind TEXT NOT NULL, question TEXT NOT NULL, tool_calls JSON NOT NULL, "
                "answer TEXT NOT NULL, created_at TEXT NOT NULL)"
            )
        )
        connection.execute(
            text("INSERT INTO agent_log VALUES (1, 1, 'report', '', '[]', 'Old.', 'then')")
        )

    engine = open_database(url)
    open_database(url)  # opening it a second time changes nothing

    assert "model" in [c["name"] for c in inspect(engine).get_columns("agent_log")]
    with Session(engine) as session:
        entry = session.get(AgentLog, 1)
        assert (entry.answer, entry.model) == ("Old.", None)  # not guessed
