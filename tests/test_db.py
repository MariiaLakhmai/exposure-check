"""The database (section 8 of the requirements)."""

import pytest
from helpers import ALL_FILES, run_file
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from exposure_check.db import load_results, open_database, save_upload


@pytest.fixture
def engine(tmp_path):
    return open_database(f"sqlite:///{tmp_path / 'test.db'}")


def test_database_has_the_four_tables(engine):
    assert sorted(inspect(engine).get_table_names()) == [
        "agent_log", "approvals", "results", "uploads",
    ]  # fmt: skip


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_results_come_back_exactly_as_saved(engine, file_name):
    results = run_file(file_name)
    with Session(engine) as session:
        upload_id = save_upload(session, file_name, "hash", 1, results).id
    with Session(engine) as session:
        assert load_results(session, upload_id) == results


def test_database_address_is_one_setting(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'chosen.db'}")
    open_database()
    assert (tmp_path / "chosen.db").exists()
