"""Shared by the agent tests."""

from helpers import run_file

from exposure_check.agent.tools import ToolBox
from exposure_check.db import open_database, save_upload


def toolbox_for(tmp_path, file_name: str, row_count: int | None = 20) -> ToolBox:
    """The agent's tools, for one test file saved in a throwaway database."""
    from sqlalchemy.orm import Session

    engine = open_database(f"sqlite:///{tmp_path / 'agent.db'}")
    with Session(engine) as session:
        saved = save_upload(session, file_name, "hash", row_count, run_file(file_name))
        oed_set_id = saved.oed_set_id
    return ToolBox(engine, oed_set_id)
