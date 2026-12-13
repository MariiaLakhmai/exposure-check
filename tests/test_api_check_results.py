"""GET /oed-sets/{oed_set_id}/check-results"""

import pytest
from helpers import ALL_FILES, expected_by_file, rule_names, run_file, upload_sample

from exposure_check.results import summarise
from exposure_check.rules import DESCRIPTIONS, RULES


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_one_line_per_rule_matching_the_answer_key(client, file_name):
    response = client.get(f"/oed-sets/{upload_sample(client, file_name)}/check-results")
    assert response.status_code == 200
    lines = response.json()
    assert [line["rule_id"] for line in lines] == list(RULES)
    expected = expected_by_file()[file_name]
    assert {line["rule_id"]: line["result"] for line in lines} == {
        rule_id: e.result for rule_id, e in expected.items()
    }


def test_each_line_has_severity_counts_and_messages(client):
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    lines = client.get(f"/oed-sets/{oed_set_id}/check-results").json()
    for line, summary in zip(lines, summarise(run_file("loc_row_errors.csv")), strict=True):
        assert line["severity"] == summary.severity
        assert line["counts"] == summary.counts
        assert line["messages"] == summary.messages
    sf05 = next(line for line in lines if line["rule_id"] == "SF05")
    assert sf05["counts"]["Failed"] == 4
    assert sf05["counts"]["Not run"] == 4


def test_each_line_has_the_rule_name_from_the_requirements(client):
    oed_set_id = upload_sample(client, "loc_clean.csv")
    lines = client.get(f"/oed-sets/{oed_set_id}/check-results").json()
    assert {line["rule_id"]: line["rule_name"] for line in lines} == rule_names()


def test_each_line_has_a_description_of_its_rule(client):
    oed_set_id = upload_sample(client, "loc_clean.csv")
    lines = client.get(f"/oed-sets/{oed_set_id}/check-results").json()
    assert list(DESCRIPTIONS) == list(RULES)
    assert {line["rule_id"]: line["description"] for line in lines} == DESCRIPTIONS
    assert all(DESCRIPTIONS.values())


def test_each_upload_has_its_own_results(client):
    clean = upload_sample(client, "loc_clean.csv")
    upload_sample(client, "loc_row_errors.csv")
    lines = client.get(f"/oed-sets/{clean}/check-results").json()
    assert {line["result"] for line in lines} == {"Passed"}


def test_unknown_upload_is_not_found(client):
    assert client.get("/oed-sets/999/check-results").status_code == 404
