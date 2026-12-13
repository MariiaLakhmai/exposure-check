"""POST /uploads/{id}/questions"""

import pytest
from helpers import upload_sample
from sqlalchemy import select
from sqlalchemy.orm import Session

from exposure_check import agent
from exposure_check.db import AgentLog

QUESTION = "Which fields have the most errors?"


def test_returns_an_answer_clearly_marked_as_mock(client):
    upload_id = upload_sample(client, "loc_row_errors.csv")
    response = client.post(f"/uploads/{upload_id}/questions", json={"question": QUESTION})
    assert response.status_code == 200
    assert response.json()["mode"] == "mock"
    assert response.json()["answer"].startswith("MOCK ANSWER.")


def test_question_and_answer_are_logged(app, client):
    upload_id = upload_sample(client, "loc_row_errors.csv")
    url = f"/uploads/{upload_id}/questions"
    answer = client.post(url, json={"question": QUESTION}).json()["answer"]
    with Session(app.state.engine) as session:
        [entry] = session.scalars(select(AgentLog).where(AgentLog.kind == "question")).all()
        assert (entry.oed_set_id, entry.kind) == (upload_id, "question")
        assert (entry.question, entry.answer) == (QUESTION, answer)
        assert entry.created_at
        assert [c["tool"] for c in entry.tool_calls] == ["get_failures_by_field"]


def test_a_failed_question_says_why_and_is_logged(app, client, monkeypatch):
    def fail(toolbox, question, settings):
        raise agent.AgentError("The usage limit is reached.")

    monkeypatch.setattr(agent, "answer_question", fail)
    upload_id = upload_sample(client, "loc_row_errors.csv")
    response = client.post(f"/uploads/{upload_id}/questions", json={"question": QUESTION})
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "The question could not be answered. The usage limit is reached."
    )
    with Session(app.state.engine) as session:
        entry = session.scalars(
            select(AgentLog).where(AgentLog.kind == "question_failed")
        ).one()
        assert (entry.question, entry.answer) == (QUESTION, "The usage limit is reached.")


def test_warns_about_a_number_no_tool_returned(client, monkeypatch):
    monkeypatch.setattr(agent, "answer_question", lambda *_: agent.Reply("There are 4321987 problems.", "mock"))
    upload_id = upload_sample(client, "loc_row_errors.csv")
    response = client.post(f"/uploads/{upload_id}/questions", json={"question": QUESTION})
    assert response.json()["unverified_numbers"] == ["4321987"]


@pytest.mark.parametrize("body", [{}, {"question": ""}, {"question": "   "}])
def test_blank_question_is_refused(client, body):
    upload_id = upload_sample(client, "loc_clean.csv")
    assert client.post(f"/uploads/{upload_id}/questions", json=body).status_code == 422


def test_unknown_upload_is_not_found(client):
    response = client.post("/uploads/999/questions", json={"question": QUESTION})
    assert response.status_code == 404
