"""The backend API (section 7 of the requirements).

Start it with:  uv run uvicorn --factory exposure_check.api:create_app
"""

import csv
import hashlib
import io
from collections.abc import Iterator
from dataclasses import asdict, fields
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import mock_agent
from .db import (
    AgentLog,
    Approval,
    Upload,
    load_results,
    open_database,
    save_upload,
)
from .engine import run_checks
from .reader import read_csv
from .results import FAILED, NOT_RUN, Result, RuleSummary, summarise
from .rules import RULES

SAMPLES = Path(__file__).parents[2] / "testdata"

router = APIRouter()


def create_app(database_url: str | None = None) -> FastAPI:
    app = FastAPI(title="Exposure Check")
    app.state.engine = open_database(database_url)
    app.include_router(router)
    return app


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as session:
        yield session


Database = Annotated[Session, Depends(get_session)]


def find_upload(upload_id: int, session: Database) -> Upload:
    upload = session.get(Upload, upload_id)
    if not upload:
        raise HTTPException(404, f"There is no upload {upload_id}.")
    return upload


ExistingUpload = Annotated[Upload, Depends(find_upload)]


def sample_names() -> list[str]:
    return sorted(p.name for p in SAMPLES.glob("*.csv"))


@router.get("/samples")
def list_samples() -> list[str]:
    """List the synthetic sample files."""
    return sample_names()


class UploadCreated(BaseModel):
    upload_id: int
    file_name: str
    row_count: int | None


@router.post("/uploads", status_code=201)
def create_upload(
    session: Database,
    file: Annotated[UploadFile, File(description="An OED Location CSV")] = None,
    sample: Annotated[str | None, Form(description="Or the name of a sample file")] = None,
) -> UploadCreated:
    """Upload a file or choose a sample, and run the checks. The file itself is not stored."""
    if bool(file) == bool(sample):
        raise HTTPException(400, "Send either a file or the name of a sample, not both.")
    if sample:
        if sample not in sample_names():
            raise HTTPException(404, f"There is no sample file called '{sample}'.")
        name, data = sample, (SAMPLES / sample).read_bytes()
    else:
        name, data = file.filename, file.file.read()

    table = read_csv(data)
    upload = save_upload(
        session,
        file_name=name,
        file_hash=hashlib.sha256(data).hexdigest(),
        row_count=None if table.bad_lines else len(table.rows),
        results=run_checks(name, data),
    )
    return UploadCreated(upload_id=upload.id, file_name=name, row_count=upload.row_count)


@router.get("/uploads/{upload_id}/results")
def rule_results(upload: ExistingUpload, session: Database) -> list[RuleSummary]:
    """One line per rule: its result, severity, counts and messages."""
    return summarise(load_results(session, upload.id))


@router.get("/uploads/{upload_id}/results/{rule_id}")
def affected_rows(rule_id: str, upload: ExistingUpload, session: Database) -> list[Result]:
    """The rows one rule Failed or could Not run on. Empty if it had no problems."""
    if rule_id not in RULES:
        raise HTTPException(404, f"There is no rule {rule_id}.")
    return [
        r
        for r in load_results(session, upload.id)
        if r.rule_id == rule_id and r.result in (FAILED, NOT_RUN)
    ]


@router.get("/uploads/{upload_id}/results.csv", response_class=Response)
def download_results(upload: ExistingUpload, session: Database) -> Response:
    """Download the results table: one line per rule, field and row."""
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=[f.name for f in fields(Result)])
    writer.writeheader()
    writer.writerows(asdict(r) for r in load_results(session, upload.id))
    return Response(
        # The byte order mark makes Excel read characters such as £ correctly.
        content=out.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="results_{upload.id}.csv"'},
    )


class Report(BaseModel):
    mode: str
    report: str


@router.post("/uploads/{upload_id}/report")
def write_report(upload: ExistingUpload, session: Database) -> Report:
    """Ask the agent to write the report. For now it returns a pre-written mock."""
    session.add(
        AgentLog(
            upload_id=upload.id,
            kind="report",
            question="",
            tool_calls=[],
            answer=mock_agent.REPORT,
        )
    )
    session.commit()
    return Report(mode="mock", report=mock_agent.REPORT)


class Question(BaseModel):
    question: str = Field(pattern=r"\S", examples=["Which fields have the most errors?"])


class Answer(BaseModel):
    mode: str
    answer: str


@router.post("/uploads/{upload_id}/questions")
def ask_question(body: Question, upload: ExistingUpload, session: Database) -> Answer:
    """Ask the agent a question. For now it returns a pre-written mock."""
    session.add(
        AgentLog(
            upload_id=upload.id,
            kind="question",
            question=body.question,
            tool_calls=[],
            answer=mock_agent.ANSWER,
        )
    )
    session.commit()
    return Answer(mode="mock", answer=mock_agent.ANSWER)


class Approved(BaseModel):
    upload_id: int
    approved_at: str


@router.post("/uploads/{upload_id}/approve")
def approve_report(upload: ExistingUpload, session: Database) -> Approved:
    """Approve the report. Approving it again keeps the first approval time."""
    report = select(AgentLog).where(AgentLog.upload_id == upload.id, AgentLog.kind == "report")
    if not session.scalars(report).first():
        raise HTTPException(409, "There is no report to approve yet. Write the report first.")
    approval = session.get(Approval, upload.id)
    if not approval:
        approval = Approval(upload_id=upload.id)
        session.add(approval)
        session.commit()
    return Approved(upload_id=upload.id, approved_at=approval.approved_at)
