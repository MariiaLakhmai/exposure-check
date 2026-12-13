"""GET /oed-sets/{oed_set_id}/check-results.csv: the AI report, a blank row, the check results."""

import csv
import io

import pytest
from helpers import ALL_FILES, rule_names, run_file, upload_sample
from sqlalchemy.orm import Session

from exposure_check import agent
from exposure_check.db import save_upload

COLUMNS = [
    "file", "rule_id", "rule_name", "field", "row", "line",
    "result", "severity", "blocked_by", "value", "message",
]  # fmt: skip


def download(client, file_name):
    return client.get(f"/oed-sets/{upload_sample(client, file_name)}/check-results.csv")


def split(response):
    """The rows of the report, and the rows of the check results table with its header."""
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"), newline="")))
    blank = rows.index([])
    return rows[:blank], rows[blank + 1 :]


def as_text(value) -> str:
    return "" if value is None else str(value)


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_after_the_report_comes_the_whole_check_results_table(client, file_name):
    response = download(client, file_name)
    assert response.status_code == 200
    _, table = split(response)
    reader = csv.DictReader(io.StringIO(_as_csv(table), newline=""))
    assert reader.fieldnames == COLUMNS
    names = rule_names()
    assert list(reader) == [
        {
            column: names[r.rule_id] if column == "rule_name" else as_text(getattr(r, column))
            for column in COLUMNS
        }
        for r in run_file(file_name)
    ]


def _as_csv(rows):
    out = io.StringIO()
    csv.writer(out).writerows(rows)
    return out.getvalue()


def test_the_report_comes_first_with_its_status_and_model(client):
    upload_id = upload_sample(client, "loc_row_errors.csv")
    response = client.get(f"/oed-sets/{upload_id}/check-results.csv")
    report, _ = split(response)
    assert report[0] == ["Report status", "ready"]
    assert report[1] == ["Report model", "mock"]
    assert response.content.decode("utf-8-sig").startswith("Report status,ready")


def test_each_paragraph_or_bullet_of_the_report_is_one_row(client):
    upload_id = upload_sample(client, "loc_row_errors.csv")
    text = client.get(f"/oed-sets/{upload_id}/report").json()["report"]
    report, _ = split(client.get(f"/oed-sets/{upload_id}/check-results.csv"))
    lines = [row[1] for row in report if row[0] == "Report"]
    # Blank lines are dropped; a line that Excel could read as a formula gets a ' in front.
    assert [line.removeprefix("'") for line in lines] == [t for t in text.splitlines() if t.strip()]
    assert len(lines) > 5


def test_a_blank_row_separates_the_report_from_the_check_results(client):
    response = download(client, "loc_clean.csv")
    text = response.content.decode("utf-8-sig")
    assert "\r\n\r\nfile,rule_id,rule_name," in text


def test_a_pending_report_says_so(app, client):
    with Session(app.state.engine) as session:
        oed_set_id = save_upload(session, "a.csv", "hash", 0, run_file("loc_clean.csv")).oed_set_id
    report, table = split(client.get(f"/oed-sets/{oed_set_id}/check-results.csv"))
    assert report == [["Report status", "pending"], ["Report", "The report is not ready yet."]]
    assert len(table) == 1 + len(run_file("loc_clean.csv"))  # the check results are still there


def test_a_failed_report_says_so_and_gives_the_reason(client, monkeypatch):
    def fail(toolbox, settings):
        raise agent.AgentError("The usage limit is reached.")

    monkeypatch.setattr(agent, "write_report", fail)
    report, table = split(download(client, "loc_row_errors.csv"))
    assert report == [
        ["Report status", "failed"],
        ["Report failure reason", "The usage limit is reached."],
    ]
    assert len(table) > 1


def test_the_warning_about_unverified_numbers_is_included(client, monkeypatch):
    monkeypatch.setattr(
        agent, "write_report", lambda *_: agent.Reply("There are 4321987 problems.", "mock")
    )
    report, _ = split(download(client, "loc_row_errors.csv"))
    assert report[-1][0] == "Warning"
    assert "4321987" in report[-1][1]


@pytest.mark.parametrize("start", ["=", "+", "-", "@"])
def test_report_lines_that_start_like_a_formula_are_made_into_text(client, monkeypatch, start):
    line = f"{start}HYPERLINK(\"http://example.com\",\"x\")"
    monkeypatch.setattr(agent, "write_report", lambda *_: agent.Reply(f"Fine.\n{line}", "mock"))
    report, _ = split(download(client, "loc_row_errors.csv"))
    texts = [row[1] for row in report if row[0] == "Report"]
    assert texts == ["Fine.", "'" + line]


def test_a_failure_reason_and_model_name_are_made_safe_too(client, monkeypatch):
    def fail(toolbox, settings):
        raise agent.AgentError("=cmd|' /C calc'!A0")

    monkeypatch.setattr(agent, "write_report", fail)
    report, _ = split(download(client, "loc_row_errors.csv"))
    assert report[1] == ["Report failure reason", "'=cmd|' /C calc'!A0"]

    monkeypatch.setattr(agent, "write_report", lambda *_: agent.Reply("Fine.", "=evil"))
    report, _ = split(download(client, "loc_row_errors.csv"))
    assert ["Report model", "'=evil"] in report


def test_no_report_cell_can_be_read_as_a_formula(client):
    report, _ = split(download(client, "loc_row_errors.csv"))
    assert any(row[1].startswith("'-") for row in report)  # the mock report has bullets
    assert not any(row[1].startswith(("=", "+", "-", "@")) for row in report)


def test_downloads_as_a_file_that_excel_reads_correctly(client):
    response = download(client, "loc_row_errors.csv")
    assert response.headers["content-type"].startswith("text/csv")
    assert (
        response.headers["content-disposition"] == 'attachment; filename="check_results_1.csv"'
    )
    assert response.content.startswith(b"\xef\xbb\xbf")
    assert "£260000".encode() in response.content


def test_unknown_oed_set_is_not_found(client):
    assert client.get("/oed-sets/999/check-results.csv").status_code == 404
