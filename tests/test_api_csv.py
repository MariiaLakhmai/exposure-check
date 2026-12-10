"""GET /uploads/{id}/results.csv"""

import csv
import io

import pytest
from helpers import ALL_FILES, rule_names, run_file, upload_sample

COLUMNS = [
    "file", "rule_id", "rule_name", "field", "row", "line",
    "result", "severity", "blocked_by", "value", "message",
]  # fmt: skip


def download(client, file_name):
    return client.get(f"/uploads/{upload_sample(client, file_name)}/results.csv")


def as_text(value) -> str:
    return "" if value is None else str(value)


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_download_is_the_whole_results_table(client, file_name):
    response = download(client, file_name)
    assert response.status_code == 200
    reader = csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"), newline=""))
    assert reader.fieldnames == COLUMNS
    names = rule_names()
    assert list(reader) == [
        {
            column: names[r.rule_id] if column == "rule_name" else as_text(getattr(r, column))
            for column in COLUMNS
        }
        for r in run_file(file_name)
    ]


def test_downloads_as_a_file_that_excel_reads_correctly(client):
    response = download(client, "loc_row_errors.csv")
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == 'attachment; filename="results_1.csv"'
    assert response.content.startswith(b"\xef\xbb\xbf")
    assert "£260000".encode() in response.content


def test_unknown_upload_is_not_found(client):
    assert client.get("/uploads/999/results.csv").status_code == 404
