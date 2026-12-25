"""GET /oed-sets/{oed_set_id}/check-results.csv: the AI report, a blank row, the check results."""

import csv
import io

import pytest
from helpers import ALL_FILES, rule_names, run_file, upload_sample
from sqlalchemy.orm import Session

from exposure_check import agent
from exposure_check.api import guard_cell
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
    # Blank lines are dropped, and a "- " bullet is written as "• ", in the CSV only.
    expected = [
        "• " + t[2:] if t.startswith("- ") else t for t in text.splitlines() if t.strip()
    ]
    assert lines == expected
    assert any(line.startswith("• ") for line in lines)
    assert "\n- " in text  # the stored report is not changed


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
    warnings = [row[1] for row in report if row[0] == "Warning"]
    assert "4321987" in warnings[0]


def test_format_problems_are_included_as_warnings(client, monkeypatch):
    monkeypatch.setattr(agent, "write_report", lambda *_: agent.Reply("Just some text.", "mock"))
    report, _ = split(download(client, "loc_row_errors.csv"))
    warnings = [row[1] for row in report if row[0] == "Warning"]
    assert "This report does not follow the required format: The heading 'Patterns' is missing." in warnings


def test_a_report_that_follows_the_format_has_no_warning_row(client):
    report, _ = split(download(client, "loc_row_errors.csv"))
    assert not [row for row in report if row[0] == "Warning"]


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
    assert not any(row[1].startswith(("=", "+", "-", "@")) for row in report)


def test_only_a_dash_and_space_bullet_becomes_a_dot_bullet(client, monkeypatch):
    text = "- A bullet\n-5 problems\n--odd\n  - indented"
    monkeypatch.setattr(agent, "write_report", lambda *_: agent.Reply(text, "mock"))
    report, _ = split(download(client, "loc_row_errors.csv"))
    assert [row[1] for row in report if row[0] == "Report"] == [
        "• A bullet",
        "'-5 problems",  # not a bullet: guarded like any other formula-like start
        "'--odd",
        "  - indented",
    ]


# Text from the uploaded file
FORMULA = '=HYPERLINK("http://example.com","click")'
UPLOAD = (
    "LocNumber,CountryCode,BuildingTIV,=cmd\n"
    f'L1,US,"{FORMULA.replace(chr(34), chr(34) * 2)}",x\n'
    "L2,US,-5,y\n"
    "L3,US,+7,z\n"
).encode()


def uploaded(client, name="=evil.csv"):
    response = client.post("/oed-sets", files={"file": (name, UPLOAD)})
    oed_set_id = response.json()["oed_set_id"]
    _, table = split(client.get(f"/oed-sets/{oed_set_id}/check-results.csv"))
    header, *rows = table
    return [dict(zip(header, row, strict=True)) for row in rows]


def test_a_formula_in_the_file_is_made_into_text_in_every_column(client):
    rows = uploaded(client)
    values = {r["value"] for r in rows}
    assert "'" + FORMULA in values
    assert FORMULA not in values
    assert {r["field"] for r in rows} >= {"'=cmd"}  # a column name from the file
    assert {r["file"] for r in rows} == {"'=evil.csv"}  # the file name
    assert any("'" + FORMULA in r["message"] for r in rows)  # the example inside a message


def test_a_negative_number_is_left_as_it_is(client):
    rows = uploaded(client)
    values = {r["value"] for r in rows}
    assert "-5" in values
    assert "'-5" not in values


@pytest.mark.parametrize(
    ("text", "guarded"),
    [
        ("=1+1", "'=1+1"),
        ("+1+1", "'+1+1"),
        ("-1+1", "'-1+1"),
        ("@SUM(A1)", "'@SUM(A1)"),
        ("\tx", "'\tx"),
        ("\rx", "'\rx"),
        ("-5", "-5"),
        ("-5.25", "-5.25"),
        ("+7", "+7"),
        ("-.5", "-.5"),
        ("-1e5", "-1e5"),
        ("-", "'-"),
        ("-5 apples", "'-5 apples"),
        ("£260000", "£260000"),
        ("BuildingTIV", "BuildingTIV"),
        ("", ""),
    ],
)
def test_guard_cell(text, guarded):
    assert guard_cell(text) == guarded


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_no_cell_in_the_check_results_can_be_read_as_a_formula(client, file_name):
    _, table = split(download(client, file_name))
    for row in table[1:]:
        for cell in row:
            assert guard_cell(cell) == cell  # nothing is left that still needs a 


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


def test_the_summary_is_in_the_csv_between_patterns_and_verdict(client):
    report, _ = split(download(client, "loc_row_errors.csv"))
    texts = [row[1] for row in report if row[0] == "Report"]
    assert texts.index("Patterns") < texts.index("Summary") < texts.index("Verdict")
    assert texts[texts.index("Summary") + 1] == "Main root causes:"
    assert "• AI summary (mock): not written, no AI was used." in texts
