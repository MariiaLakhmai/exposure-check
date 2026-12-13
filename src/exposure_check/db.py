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
    select,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

from .results import Result

DEFAULT_URL = f"sqlite:///{Path(__file__).parents[2] / 'exposure_check.db'}"


def utc_now() -> str:
    """The time now, as text with the time zone, e.g. 2026-01-31T09:30:00+00:00."""
    return datetime.now(UTC).isoformat(timespec="seconds")


class Base(DeclarativeBase):
    pass


class OedSet(Base):
    """One submission. It can later hold up to four OED files; slice 1 saves one."""

    __tablename__ = "oed_set"

    oed_set_id: Mapped[int] = mapped_column(primary_key=True)
    uploaded_at: Mapped[str] = mapped_column(Text, default=utc_now)

    files: Mapped[list["OedFile"]] = relationship(order_by="OedFile.oed_file_id")


class OedFile(Base):
    """One file in a submission."""

    __tablename__ = "oed_file"

    oed_file_id: Mapped[int] = mapped_column(primary_key=True)
    oed_set_id: Mapped[int] = mapped_column(ForeignKey("oed_set.oed_set_id"), index=True)
    # Location, Account, ReinsInfo, ReinsScope or unknown (section 3)
    file_type: Mapped[str] = mapped_column(Text)
    file_name: Mapped[str] = mapped_column(Text)
    file_hash: Mapped[str] = mapped_column(Text)  # SHA-256 of the file's bytes
    row_count: Mapped[int | None]  # empty when the file could not be read


class ResultLine(Base):
    """One line of the check results (section 5)."""

    __tablename__ = "check_results"

    check_result_id: Mapped[int] = mapped_column(primary_key=True)  # keeps the lines in order
    oed_file_id: Mapped[int] = mapped_column(ForeignKey("oed_file.oed_file_id"), index=True)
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


class AgentReport(Base):
    """One attempt at the AI report. Questions and answers are not stored anywhere."""

    __tablename__ = "agent_report"

    agent_report_id: Mapped[int] = mapped_column(primary_key=True)
    oed_set_id: Mapped[int] = mapped_column(ForeignKey("oed_set.oed_set_id"), index=True)
    status: Mapped[str] = mapped_column(Text)  # "ready" or "failed"
    report: Mapped[str] = mapped_column(Text)  # empty if the attempt failed
    failure_reason: Mapped[str] = mapped_column(Text)  # empty if the attempt worked
    tool_calls: Mapped[list] = mapped_column(JSON)  # each with its inputs and outputs
    # The model named in the response. Empty if the agent failed.
    model: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)


def open_database(url: str | None = None) -> Engine:
    """Connect to the database and create any missing tables.

    The address is the DATABASE_URL setting; without it, a SQLite file in the project folder.
    A database made before these tables existed is not upgraded: delete it and this makes a new one.
    """
    engine = create_engine(url or os.environ.get("DATABASE_URL") or DEFAULT_URL)
    Base.metadata.create_all(engine)
    return engine


def save_upload(
    session: Session,
    file_name: str,
    file_hash: str,
    row_count: int | None,
    results: list[Result],
    file_type: str = "Location",
) -> OedSet:
    """Save one submission holding one file, and the results of the checks on it."""
    oed_file = OedFile(
        file_type=file_type,
        file_name=file_name,
        file_hash=file_hash,
        row_count=row_count,
    )
    oed_set = OedSet(files=[oed_file])
    session.add(oed_set)
    session.flush()  # gives the set and the file their IDs
    session.add_all(ResultLine(oed_file_id=oed_file.oed_file_id, **asdict(r)) for r in results)
    session.commit()
    return oed_set


def load_results(session: Session, oed_set_id: int) -> list[Result]:
    """The saved results table for one submission, in the order the checks produced it."""
    lines = session.scalars(
        select(ResultLine)
        .join(OedFile)
        .where(OedFile.oed_set_id == oed_set_id)
        .order_by(OedFile.oed_file_id, ResultLine.check_result_id)
    )
    return [Result(**{f.name: getattr(line, f.name) for f in fields(Result)}) for line in lines]
