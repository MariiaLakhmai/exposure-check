"""The database (section 8 of the requirements)."""

import pytest
from helpers import ALL_FILES, run_file
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from exposure_check.db import OedFile, OedSet, load_results, open_database, save_upload


@pytest.fixture
def engine(tmp_path):
    return open_database(f"sqlite:///{tmp_path / 'test.db'}")


def test_database_has_the_tables_in_section_8(engine):
    assert sorted(inspect(engine).get_table_names()) == [
        "agent_report", "check_results", "oed_file", "oed_set",
    ]  # fmt: skip


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_results_come_back_exactly_as_saved(engine, file_name):
    results = run_file(file_name)
    with Session(engine) as session:
        oed_set_id = save_upload(session, file_name, "hash", 1, results).oed_set_id
    with Session(engine) as session:
        assert load_results(session, oed_set_id) == results


def test_database_address_is_one_setting(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'chosen.db'}")
    open_database()
    assert (tmp_path / "chosen.db").exists()


def test_one_set_holds_its_file_and_the_results_belong_to_the_file(engine):
    results = run_file("loc_row_errors.csv")
    with Session(engine) as session:
        oed_set = save_upload(session, "a.csv", "hash", 20, results)
        [oed_file] = oed_set.files
        assert (oed_file.oed_set_id, oed_file.file_name, oed_file.row_count) == (
            oed_set.oed_set_id,
            "a.csv",
            20,
        )
        assert oed_file.file_type == "Location"
        assert oed_set.uploaded_at


def test_each_set_has_its_own_results(engine):
    with Session(engine) as session:
        first = save_upload(session, "a.csv", "h1", 1, run_file("loc_clean.csv"))
        second = save_upload(session, "b.csv", "h2", 1, run_file("loc_row_errors.csv"))
        assert load_results(session, first.oed_set_id) == run_file("loc_clean.csv")
        assert load_results(session, second.oed_set_id) == run_file("loc_row_errors.csv")
        assert len(session.query(OedSet).all()) == 2
        assert len(session.query(OedFile).all()) == 2
