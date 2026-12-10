"""POST /uploads/{id}/report (mock until step 4)."""

from helpers import upload_sample
from sqlalchemy import select
from sqlalchemy.orm import Session

from exposure_check.db import AgentLog


def test_returns_a_report_clearly_marked_as_mock(client):
    upload_id = upload_sample(client, "loc_row_errors.csv")
    response = client.post(f"/uploads/{upload_id}/report")
    assert response.status_code == 200
    assert response.json()["mode"] == "mock"
    assert response.json()["report"].startswith("MOCK REPORT.")


def test_report_request_is_logged(app, client):
    upload_id = upload_sample(client, "loc_row_errors.csv")
    report = client.post(f"/uploads/{upload_id}/report").json()["report"]
    with Session(app.state.engine) as session:
        [entry] = session.scalars(select(AgentLog)).all()
        assert (entry.upload_id, entry.kind, entry.question) == (upload_id, "report", "")
        assert entry.answer == report
        assert entry.tool_calls == []
        assert entry.created_at


def test_unknown_upload_is_not_found(client):
    assert client.post("/uploads/999/report").status_code == 404
