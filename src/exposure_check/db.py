"""The database: the tables in section 8 of the requirements."""

import os
from dataclasses import asdict, fields
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import (
    JSON,
    Engine,
    ForeignKey,
    Text,
    create_engine,
    inspect,
    select,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from .results import Result

DEFAULT_URL = f"sqlite:///{Path(__file__).parents[2] / 'exposure_check.db'}"


def utc_now() -> str:
    """The time now, as text with the time zone, e.g. 2026-01-31T09:30:00+00:00."""
    return datetime.now(UTC).isoformat(timespec="seconds")


class Base(DeclarativeBase):
    pass


class Upload(Base):
    __tablename__ = "uploads"

    id: Mapped[int] = mapped_column(primary_key=True)
    file_name: Mapped[str] = mapped_column(Text)
    file_hash: Mapped[str] = mapped_column(Text)  # SHA-256 of the file's bytes
    uploaded_at: Mapped[str] = mapped_column(Text, default=utc_now)
    row_count: Mapped[int | None]  # empty when the file could not be read


class ResultLine(Base):
    """One line of the results table (section 5)."""

    __tablename__ = "results"

    id: Mapped[int] = mapped_column(primary_key=True)  # keeps the lines in order
    upload_id: Mapped[int] = mapped_column(ForeignKey("uploads.id"), index=True)
    file: Mapped[str] = mapped_column(Text)
    rule_id: Mapped[str] = mapped_column(Text)
    field: Mapped[str] = mapped_column(Text)
    row: Mapped[int | None]
    line: Mapped[int | None]
    result: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(Text)
    blocked_by: Mapped[str] = mapped_column(Text)
    value: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)


class AgentLog(Base):
    __tablename__ = "agent_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    upload_id: Mapped[int] = mapped_column(ForeignKey("uploads.id"), index=True)
    # "report" or "question"; "report_failed" or "question_failed" if the agent failed
    kind: Mapped[str] = mapped_column(Text)
    question: Mapped[str] = mapped_column(Text)  # empty for a report
    tool_calls: Mapped[list] = mapped_column(JSON)  # each with its inputs and outputs
    answer: Mapped[str] = mapped_column(Text)
    # The model named in the response. Empty if the agent failed, and in older entries.
    model: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)


def open_database(url: str | None = None) -> Engine:
    """Connect to the database and create any missing tables.

    The address is the DATABASE_URL setting; without it, a SQLite file in the project folder.
    """
    engine = create_engine(url or os.environ.get("DATABASE_URL") or DEFAULT_URL)
    Base.metadata.create_all(engine)
    _add_model_column(engine)
    return engine


def _add_model_column(engine: Engine) -> None:
    """Add agent_log.model to a database made before it existed. Nothing else changes."""
    if "model" not in {c["name"] for c in inspect(engine).get_columns("agent_log")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE agent_log ADD COLUMN model TEXT"))


def save_upload(
    session: Session,
    file_name: str,
    file_hash: str,
    row_count: int | None,
    results: list[Result],
) -> Upload:
    upload = Upload(file_name=file_name, file_hash=file_hash, row_count=row_count)
    session.add(upload)
    session.flush()  # gives the upload its ID
    session.add_all(ResultLine(upload_id=upload.id, **asdict(r)) for r in results)
    session.commit()
    return upload


def load_results(session: Session, upload_id: int) -> list[Result]:
    """The saved results table for one upload, in the order the checks produced it."""
    lines = session.scalars(
        select(ResultLine).where(ResultLine.upload_id == upload_id).order_by(ResultLine.id)
    )
    return [Result(**{f.name: getattr(line, f.name) for f in fields(Result)}) for line in lines]
