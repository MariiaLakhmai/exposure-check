"""POST /uploads/{id}/approve"""

from helpers import upload_sample
from sqlalchemy import select
from sqlalchemy.orm import Session

from exposure_check.db import Approval


def approvals(app):
    with Session(app.state.engine) as session:
        return [(a.upload_id, a.approved_at) for a in session.scalars(select(Approval))]


def test_approval_is_saved_with_its_time(app, client):
    upload_id = upload_sample(client, "loc_row_errors.csv")
    client.post(f"/uploads/{upload_id}/report")
    response = client.post(f"/uploads/{upload_id}/approve")
    assert response.status_code == 200
    assert approvals(app) == [(upload_id, response.json()["approved_at"])]


def test_cannot_approve_before_there_is_a_report(app, client):
    upload_id = upload_sample(client, "loc_row_errors.csv")
    client.post(f"/uploads/{upload_id}/questions", json={"question": "Why?"})
    assert client.post(f"/uploads/{upload_id}/approve").status_code == 409
    assert approvals(app) == []


def test_approving_twice_keeps_the_first_approval(app, client):
    upload_id = upload_sample(client, "loc_row_errors.csv")
    client.post(f"/uploads/{upload_id}/report")
    first = client.post(f"/uploads/{upload_id}/approve").json()
    assert client.post(f"/uploads/{upload_id}/approve").json() == first
    assert len(approvals(app)) == 1


def test_unknown_upload_is_not_found(client):
    assert client.post("/uploads/999/approve").status_code == 404
