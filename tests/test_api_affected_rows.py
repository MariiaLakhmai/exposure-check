"""GET /oed-sets/{oed_set_id}/check-results/{rule_id}"""

import pytest
from helpers import ALL_FILES, expected_by_file, upload_sample

from exposure_check.rules import RULES


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_affected_rows_match_the_answer_key(client, file_name):
    oed_set_id = upload_sample(client, file_name)
    for rule_id, expected in expected_by_file()[file_name].items():
        response = client.get(f"/oed-sets/{oed_set_id}/check-results/{rule_id}")
        assert response.status_code == 200
        lines = response.json()
        failed = [line for line in lines if line["result"] == "Failed"]
        blocked = [line for line in lines if line["result"] == "Not run"]
        assert len(failed) + len(blocked) == len(lines)

        assert bool(failed) == (expected.result == "Failed")
        if rule_id == "FL01":
            assert {line["line"] for line in failed} == expected.failed_lines
        else:
            rows = {line["row"] for line in failed if line["row"] is not None}
            assert rows == expected.failed_rows
        if expected.failed_fields:
            assert {line["field"] for line in failed} == expected.failed_fields
        assert {line["blocked_by"] for line in blocked} == (
            {expected.blocked_by} if expected.blocked_by else set()
        )
        if expected.blocked_rows:
            assert {line["row"] for line in blocked} == expected.blocked_rows


def test_shows_row_field_value_and_message(client):
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    first = client.get(f"/oed-sets/{oed_set_id}/check-results/SF04").json()[0]
    assert first["row"] == 5
    assert first["field"] == "BuildingTIV"
    assert first["value"] == "£260000"
    assert first["message"].startswith("1 values in BuildingTIV are not valid ")
    assert "'£260000'" in first["message"]


@pytest.mark.parametrize("path", ["999/check-results/SF04", "1/check-results/XX99"])
def test_unknown_upload_or_rule_is_not_found(client, path):
    upload_sample(client, "loc_clean.csv")
    assert client.get(f"/oed-sets/{path}").status_code == 404


def test_rule_with_no_problems_has_no_affected_rows(client):
    oed_set_id = upload_sample(client, "loc_clean.csv")
    for rule_id in RULES:
        assert client.get(f"/oed-sets/{oed_set_id}/check-results/{rule_id}").json() == []
