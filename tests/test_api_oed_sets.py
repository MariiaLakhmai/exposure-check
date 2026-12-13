"""POST /oed-sets"""

import hashlib

import pytest
from helpers import ALL_FILES, TESTDATA, run_file
from sqlalchemy import select
from sqlalchemy.orm import Session

from exposure_check.db import OedFile, OedSet, load_results


def saved(app, oed_set_id):
    with Session(app.state.engine) as session:
        oed_set = session.get(OedSet, oed_set_id)
        return oed_set, oed_set.files, load_results(session, oed_set_id)


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_choosing_a_sample_saves_the_results(app, client, file_name):
    response = client.post("/oed-sets", data={"sample": file_name})
    assert response.status_code == 201
    _, [oed_file], results = saved(app, response.json()["oed_set_id"])
    assert oed_file.file_name == file_name
    assert results == run_file(file_name)


def test_uploading_a_file_saves_its_name_hash_time_and_row_count(app, client):
    data = (TESTDATA / "loc_row_errors.csv").read_bytes()
    response = client.post("/oed-sets", files={"file": ("my_locations.csv", data)})
    assert response.status_code == 201
    assert response.json()["row_count"] == 20

    oed_set, [oed_file], results = saved(app, response.json()["oed_set_id"])
    assert oed_file.file_name == "my_locations.csv"
    assert oed_file.file_hash == hashlib.sha256(data).hexdigest()
    assert oed_set.uploaded_at
    assert oed_file.row_count == 20
    assert {r.file for r in results} == {"my_locations.csv"}


def test_row_count_is_left_empty_when_the_file_cannot_be_read(client):
    response = client.post("/oed-sets", data={"sample": "loc_fl01_ragged_rows.csv"})
    assert response.json()["row_count"] is None


def test_row_count_is_zero_for_a_header_only_file(client):
    response = client.post("/oed-sets", data={"sample": "loc_fl02_header_only.csv"})
    assert response.json()["row_count"] == 0


@pytest.mark.parametrize(
    "request_parts",
    [{}, {"data": {"sample": "loc_clean.csv"}, "files": {"file": ("a.csv", b"x")}}],
    ids=["neither", "both"],
)
def test_needs_exactly_one_of_file_or_sample(client, request_parts):
    assert client.post("/oed-sets", **request_parts).status_code == 400


@pytest.mark.parametrize("name", ["nope.csv", "../pyproject.toml", "answer_key.md"])
def test_only_listed_samples_can_be_chosen(app, client, name):
    assert client.post("/oed-sets", data={"sample": name}).status_code == 404
    with Session(app.state.engine) as session:
        assert session.scalars(select(OedSet)).all() == []
        assert session.scalars(select(OedFile)).all() == []


def test_slice_1_stores_every_file_as_location(app, client, monkeypatch):
    monkeypatch.delenv("FILE_TYPE_DETECTION", raising=False)
    monkeypatch.setattr("exposure_check.file_type.ENV_FILE", "/nonexistent/.env")
    data = b"PolNumber,AccNumber\nP1,A1\n"  # looks like an Account file
    response = client.post("/oed-sets", files={"file": ("policies.csv", data)})
    _, [oed_file], _ = saved(app, response.json()["oed_set_id"])
    assert oed_file.file_type == "Location"


def test_with_the_rule_on_the_stored_type_comes_from_the_column_names(app, client, monkeypatch):
    monkeypatch.setenv("FILE_TYPE_DETECTION", "on")
    stored = {}
    for name, data in {
        "location": b"LocNumber\nL1\n",
        "account": b"PolNumber,AccNumber\nP1,A1\n",
        "unreadable": b"LocNumber,CountryCode\nL1\n",  # a row with a missing value
    }.items():
        response = client.post("/oed-sets", files={"file": (f"{name}.csv", data)})
        _, [oed_file], _ = saved(app, response.json()["oed_set_id"])
        stored[name] = oed_file.file_type
    assert stored == {
        "location": "Location",
        "account": "Account",
        "unreadable": "unknown",
    }
