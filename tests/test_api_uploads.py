"""POST /uploads"""

import hashlib

import pytest
from helpers import ALL_FILES, TESTDATA, run_file
from sqlalchemy import select
from sqlalchemy.orm import Session

from exposure_check.db import Upload, load_results


def saved(app, upload_id):
    with Session(app.state.engine) as session:
        return session.get(Upload, upload_id), load_results(session, upload_id)


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_choosing_a_sample_saves_the_results(app, client, file_name):
    response = client.post("/uploads", data={"sample": file_name})
    assert response.status_code == 201
    upload, results = saved(app, response.json()["upload_id"])
    assert upload.file_name == file_name
    assert results == run_file(file_name)


def test_uploading_a_file_saves_its_name_hash_time_and_row_count(app, client):
    data = (TESTDATA / "loc_row_errors.csv").read_bytes()
    response = client.post("/uploads", files={"file": ("my_locations.csv", data)})
    assert response.status_code == 201
    assert response.json()["row_count"] == 20

    upload, results = saved(app, response.json()["upload_id"])
    assert upload.file_name == "my_locations.csv"
    assert upload.file_hash == hashlib.sha256(data).hexdigest()
    assert upload.uploaded_at
    assert upload.row_count == 20
    assert {r.file for r in results} == {"my_locations.csv"}


def test_row_count_is_left_empty_when_the_file_cannot_be_read(client):
    response = client.post("/uploads", data={"sample": "loc_fl01_ragged_rows.csv"})
    assert response.json()["row_count"] is None


def test_row_count_is_zero_for_a_header_only_file(client):
    response = client.post("/uploads", data={"sample": "loc_fl02_header_only.csv"})
    assert response.json()["row_count"] == 0


@pytest.mark.parametrize(
    "request_parts",
    [{}, {"data": {"sample": "loc_clean.csv"}, "files": {"file": ("a.csv", b"x")}}],
    ids=["neither", "both"],
)
def test_needs_exactly_one_of_file_or_sample(client, request_parts):
    assert client.post("/uploads", **request_parts).status_code == 400


@pytest.mark.parametrize("name", ["nope.csv", "../pyproject.toml", "answer_key.md"])
def test_only_listed_samples_can_be_chosen(app, client, name):
    assert client.post("/uploads", data={"sample": name}).status_code == 404
    with Session(app.state.engine) as session:
        assert session.scalars(select(Upload)).all() == []
