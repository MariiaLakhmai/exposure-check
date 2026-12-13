"""The backend API (section 7 of the requirements).

Start it with:  uv run uvicorn --factory exposure_check.api:create_app
"""

import csv
import hashlib
import io
import logging
import re
from collections.abc import Iterator
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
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
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from . import agent
from .db import AgentReport, OedSet, ResultLine, load_results, open_database, save_upload
from .file_type import file_type_of
from .engine import run_checks
from .reader import read_csv
from .results import FAILED, NOT_RUN, Result, RuleSummary, summarise
from .rules import RULES

SAMPLES = Path(__file__).parents[2] / "testdata"

router = APIRouter()
logger = logging.getLogger(__name__)


def create_app(database_url: str | None = None) -> FastAPI:
    app = FastAPI(title="Exposure Check")
    app.state.engine = open_database(database_url)
    app.include_router(router)
    return app


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as session:
        yield session


Database = Annotated[Session, Depends(get_session)]


def find_oed_set(oed_set_id: int, session: Database) -> OedSet:
    oed_set = session.get(OedSet, oed_set_id)
    if not oed_set:
        raise HTTPException(404, f"There is no OED set {oed_set_id}.")
    return oed_set


ExistingOedSet = Annotated[OedSet, Depends(find_oed_set)]


def sample_names() -> list[str]:
    return sorted(p.name for p in SAMPLES.glob("*.csv"))


@router.get("/samples")
def list_samples() -> list[str]:
    """List the synthetic sample files."""
    return sample_names()


class OedSetCreated(BaseModel):
    oed_set_id: int
    file_name: str
    row_count: int | None


@router.post("/oed-sets", status_code=201)
def create_oed_set(
    request: Request,
    background: BackgroundTasks,
    session: Database,
    file: Annotated[UploadFile, File(description="An OED Location CSV")] = None,
    sample: Annotated[str | None, Form(description="Or the name of a sample file")] = None,
) -> OedSetCreated:
    """Upload a file or choose a sample, and run the checks. The file itself is not stored.

    The report is then written automatically, after this has replied.
    """
    if bool(file) == bool(sample):
        raise HTTPException(400, "Send either a file or the name of a sample, not both.")
    if sample:
        if sample not in sample_names():
            raise HTTPException(404, f"There is no sample file called '{sample}'.")
        name, data = sample, (SAMPLES / sample).read_bytes()
    else:
        name, data = file.filename, file.file.read()

    table = read_csv(data)
    oed_set = save_upload(
        session,
        file_name=name,
        file_hash=hashlib.sha256(data).hexdigest(),
        row_count=None if table.bad_lines else len(table.rows),
        results=run_checks(name, data),
        file_type=file_type_of(table.header),
    )
    background.add_task(write_report, request.app.state.engine, oed_set.oed_set_id)
    return OedSetCreated(
        oed_set_id=oed_set.oed_set_id, file_name=name, row_count=oed_set.files[0].row_count
    )


class HistoryFile(BaseModel):
    oed_file_id: int
    file_type: str
    file_name: str
    row_count: int | None  # empty when the file could not be read


class HistorySet(BaseModel):
    oed_set_id: int
    uploaded_at: str  # UTC, e.g. 2026-01-31T09:30:00+00:00
    files: list[HistoryFile]


@router.get("/oed-sets")
def list_oed_sets(session: Database) -> list[HistorySet]:
    """The OED sets for the Checks & Reports History sidebar, newest first. It only reads what is saved.

    A set is listed when its latest report attempt is ready and at least one of its files has
    saved check results. Only those files are listed. Nothing is run and the agent is not called.
    """
    latest_attempt = select(func.max(AgentReport.agent_report_id)).group_by(AgentReport.oed_set_id)
    ready_sets = session.scalars(
        select(OedSet)
        .join(AgentReport, AgentReport.oed_set_id == OedSet.oed_set_id)
        .where(AgentReport.agent_report_id.in_(latest_attempt), AgentReport.status == "ready")
        .order_by(OedSet.uploaded_at.desc(), OedSet.oed_set_id.desc())
    ).all()
    with_results = set(session.scalars(select(ResultLine.oed_file_id).distinct()))
    saved = []
    for oed_set in ready_sets:
        files = [
            HistoryFile(
                oed_file_id=f.oed_file_id,
                file_type=f.file_type,
                file_name=f.file_name,
                row_count=f.row_count,
            )
            for f in oed_set.files
            if f.oed_file_id in with_results
        ]
        if files:
            saved.append(HistorySet(oed_set_id=oed_set.oed_set_id, uploaded_at=oed_set.uploaded_at, files=files))
    return saved


@router.get("/oed-sets/{oed_set_id}/check-results")
def rule_results(oed_set: ExistingOedSet, session: Database) -> list[RuleSummary]:
    """One line per rule: its result, severity, counts and messages."""
    return summarise(load_results(session, oed_set.oed_set_id))


@router.get("/oed-sets/{oed_set_id}/check-results/{rule_id}")
def affected_rows(rule_id: str, oed_set: ExistingOedSet, session: Database) -> list[Result]:
    """The rows one rule Failed or could Not run on. Empty if it had no problems."""
    if rule_id not in RULES:
        raise HTTPException(404, f"There is no rule {rule_id}.")
    return [
        r
        for r in load_results(session, oed_set.oed_set_id)
        if r.rule_id == rule_id and r.result in (FAILED, NOT_RUN)
    ]


# Excel reads a cell that starts with one of these as a formula.
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")
PLAIN_NUMBER = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")


def guard_report_line(text: str) -> str:
    """Report text for the CSV. A leading '- ' bullet is written as '• '. Any other text
    that Excel could read as a formula gets a ' in front, so it shows as text."""
    if text.startswith("- "):
        return "• " + text[2:]
    return "'" + text if text.startswith(FORMULA_STARTS) else text


def guard_cell(text: str) -> str:
    """Text from the uploaded file for the CSV: a ' in front if Excel could read it as a
    formula. A plain number such as -5 is left as it is."""
    if text.startswith(FORMULA_STARTS) and not PLAIN_NUMBER.fullmatch(text):
        return "'" + text
    return text


def report_rows(report: "Report") -> list[list[str]]:
    """The AI report as CSV rows: a label, then its text. One row per paragraph or bullet."""
    rows = [["Report status", report.status]]
    if report.status == "pending":
        rows.append(["Report", "The report is not ready yet."])
    elif report.status == "failed":
        rows.append(["Report failure reason", report.reason])
    else:
        if report.model:
            rows.append(["Report model", report.model])
        rows += [["Report", line] for line in report.report.splitlines() if line.strip()]
        if report.unverified_numbers:
            numbers = ", ".join(report.unverified_numbers)
            message = f"Numbers in the report that are not in the check results: {numbers}"
            rows.append(["Warning", message])
        rows += [
            ["Warning", f"This report does not follow the required format: {problem}"]
            for problem in report.format_problems
        ]
    return [[label, guard_report_line(text)] for label, text in rows]


@router.get("/oed-sets/{oed_set_id}/check-results.csv", response_class=Response)
def download_results(oed_set: ExistingOedSet, session: Database) -> Response:
    """Download one CSV: the AI report first, a blank row, then the check results.

    The check results are one line per rule, field and row, with the rule name.
    """
    columns = [f.name for f in fields(Result)]
    columns.insert(columns.index("rule_id") + 1, "rule_name")
    out = io.StringIO()
    csv.writer(out).writerows(report_rows(latest_report(session, oed_set.oed_set_id)))
    csv.writer(out).writerow([])
    writer = csv.DictWriter(out, fieldnames=columns)
    writer.writeheader()
    writer.writerows(
        {
            column: guard_cell(value) if isinstance(value, str) else value
            for column, value in {**asdict(r), "rule_name": RULES[r.rule_id].defect}.items()
        }
        for r in load_results(session, oed_set.oed_set_id)
    )
    return Response(
        # The byte order mark makes Excel read characters such as £ correctly.
        content=out.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="check_results_{oed_set.oed_set_id}.csv"'
        },
    )


UNEXPECTED = "Unexpected error. The details are in the backend's Terminal window."


@dataclass
class AgentRun:
    worked: bool
    text: str  # the reply, or the reason it failed
    model: str | None  # only a reply names its model
    tool_calls: list[dict]


def run_agent(engine: Engine, oed_set_id: int, question: str = "") -> AgentRun:
    """Get the report (no question) or an answer from the agent. Saves nothing."""
    kind = "question" if question else "report"
    toolbox = agent.ToolBox(engine, oed_set_id)
    model = None
    try:
        settings = agent.load_settings()
        if question:
            reply = agent.answer_question(toolbox, question, settings)
        else:
            reply = agent.write_report(toolbox, settings)
        worked, text, model = True, reply.text, reply.model or None
    except agent.AgentError as error:
        worked, text = False, str(error)
    except Exception:
        logger.exception("The %s for OED set %s failed", kind, oed_set_id)
        worked, text = False, UNEXPECTED
    return AgentRun(worked, text, model, toolbox.calls)


def write_report(engine: Engine, oed_set_id: int) -> None:
    """Write the report and save the attempt, with its tool calls. Questions are never saved."""
    run = run_agent(engine, oed_set_id)
    with Session(engine) as session:
        session.add(
            AgentReport(
                oed_set_id=oed_set_id,
                status="ready" if run.worked else "failed",
                report=run.text if run.worked else "",
                failure_reason="" if run.worked else run.text,
                tool_calls=run.tool_calls,
                model=run.model,
            )
        )
        session.commit()


class Report(BaseModel):
    status: Literal["pending", "ready", "failed"]
    mode: str
    report: str = ""  # only when ready
    reason: str = ""  # only when failed
    model: str = ""  # the model that wrote the report, if known
    unverified_numbers: list[str] = []  # numbers in the report that no tool returned
    format_problems: list[str] = []  # what is wrong with the report's format (section 10)


def latest_report(session: Session, oed_set_id: int) -> Report:
    mode = agent.load_settings().mode
    entry = session.scalars(
        select(AgentReport)
        .where(AgentReport.oed_set_id == oed_set_id)
        .order_by(AgentReport.agent_report_id.desc())
    ).first()
    if not entry:
        return Report(status="pending", mode=mode)
    if entry.status == "failed":
        return Report(status="failed", mode=mode, reason=entry.failure_reason)
    return Report(
        status="ready",
        mode=mode,
        report=entry.report,
        model=entry.model or "",
        unverified_numbers=agent.unverified_numbers(entry.report, entry.tool_calls),
        format_problems=agent.format_problems(entry.report, entry.tool_calls),
    )


@router.get("/oed-sets/{oed_set_id}/report")
def get_report(oed_set: ExistingOedSet, session: Database) -> Report:
    """The AI report: pending (not ready yet), ready, or failed with the reason."""
    return latest_report(session, oed_set.oed_set_id)


@router.post("/oed-sets/{oed_set_id}/report")
def retry_report(request: Request, oed_set: ExistingOedSet, session: Database) -> Report:
    """Try again after the report failed. Replies when the new attempt has finished."""
    if latest_report(session, oed_set.oed_set_id).status != "failed":
        raise HTTPException(409, "The report has not failed, so there is nothing to try again.")
    write_report(request.app.state.engine, oed_set.oed_set_id)
    return latest_report(session, oed_set.oed_set_id)


class Question(BaseModel):
    question: str = Field(pattern=r"\S", examples=["Which fields have the most errors?"])


class Answer(BaseModel):
    mode: str
    answer: str
    model: str = ""  # the model that wrote the answer, if known
    unverified_numbers: list[str] = []  # numbers in the answer that no tool returned


@router.post("/oed-sets/{oed_set_id}/questions")
def ask_question(request: Request, body: Question, oed_set: ExistingOedSet) -> Answer:
    """Ask the agent a question about this OED set's results. The question and answer are not stored."""
    run = run_agent(request.app.state.engine, oed_set.oed_set_id, body.question)
    if not run.worked:
        raise HTTPException(503, f"The question could not be answered. {run.text}")
    # Nothing is saved: the number check uses this answer's own tool results, then they go.
    return Answer(
        mode=agent.load_settings().mode,
        answer=run.text,
        model=run.model or "",
        unverified_numbers=agent.unverified_numbers(run.text, run.tool_calls, body.question),
    )
