"""POST /oed-sets/{oed_set_id}/questions"""

import pytest
from helpers import upload_sample
from sqlalchemy import select
from sqlalchemy.orm import Session

from exposure_check import agent
from exposure_check.db import AgentReport

QUESTION = "Which fields have the most errors?"


def test_returns_an_answer_clearly_marked_as_mock(client):
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    response = client.post(f"/oed-sets/{oed_set_id}/questions", json={"question": QUESTION})
    assert response.status_code == 200
    assert response.json()["mode"] == "mock"
    assert response.json()["answer"].startswith("MOCK ANSWER.")


def everything_saved(app) -> str:
    """Every row of every table, as one piece of text."""
    connection = app.state.engine.raw_connection()
    try:
        return "\n".join(connection.iterdump())
    finally:
        connection.close()


def test_a_question_and_its_answer_are_not_stored(app, client):
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    before = everything_saved(app)
    answer = client.post(f"/oed-sets/{oed_set_id}/questions", json={"question": QUESTION}).json()
    after = everything_saved(app)
    assert after == before  # not a single row added or changed
    assert QUESTION not in after
    assert answer["answer"] not in after
    with Session(app.state.engine) as session:
        assert len(session.scalars(select(AgentReport)).all()) == 1  # the report only


def test_a_failed_question_says_why_and_stores_nothing(app, client, monkeypatch):
    def fail(toolbox, question, settings):
        raise agent.AgentError("The usage limit is reached.")

    monkeypatch.setattr(agent, "answer_question", fail)
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    before = everything_saved(app)
    response = client.post(f"/oed-sets/{oed_set_id}/questions", json={"question": QUESTION})
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "The question could not be answered. The usage limit is reached."
    )
    assert everything_saved(app) == before


def test_no_warning_when_every_number_comes_from_the_answers_own_tool_results(client):
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    answer = client.post(f"/oed-sets/{oed_set_id}/questions", json={"question": QUESTION}).json()
    assert any(ch.isdigit() for ch in answer["answer"])
    assert answer["unverified_numbers"] == []


def test_warns_about_a_number_no_tool_returned(client, monkeypatch):
    monkeypatch.setattr(agent, "answer_question", lambda *_: agent.Reply("There are 4321987 problems.", "mock"))
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    response = client.post(f"/oed-sets/{oed_set_id}/questions", json={"question": QUESTION})
    assert response.json()["unverified_numbers"] == ["4321987"]


@pytest.mark.parametrize("body", [{}, {"question": ""}, {"question": "   "}])
def test_blank_question_is_refused(client, body):
    oed_set_id = upload_sample(client, "loc_clean.csv")
    assert client.post(f"/oed-sets/{oed_set_id}/questions", json=body).status_code == 422


def test_unknown_upload_is_not_found(client):
    response = client.post("/oed-sets/999/questions", json={"question": QUESTION})
    assert response.status_code == 404
