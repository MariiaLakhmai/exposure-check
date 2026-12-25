"""GET /oed-sets/{oed_set_id}/check-results"""

import csv
import io

import pytest
from helpers import (
    ALL_FILES,
    TESTDATA,
    expected_by_file,
    rule_names,
    run_file,
    upload_sample,
)

from exposure_check.results import summarise
from exposure_check.rules import DESCRIPTIONS, PASSED_TEXT, RULES
from exposure_check.spec import REQUIRED_FIELDS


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


def test_each_line_names_the_fields_that_failed_by_the_first_row_that_fails(client):
    oed_set_id = upload_sample(client, "loc_row_errors.csv")
    lines = {l["rule_id"]: l for l in client.get(f"/oed-sets/{oed_set_id}/check-results").json()}
    assert lines["SF04"]["fields"] == ["BuildingTIV", "ContentsTIV", "YearBuilt", "OtherTIV"]
    assert lines["SF02"]["fields"] == ["LocNumber", "LocCurrency", "LocPerilsCovered"]
    assert lines["SF05"]["fields"] == ["Latitude", "Longitude", "BuildingTIV", "NumberOfStoreys"]
    assert lines["FL01"]["fields"] == []  # a rule that passed has no failed fields


def test_each_line_has_a_short_sentence_for_when_it_passed(client):
    oed_set_id = upload_sample(client, "loc_clean.csv")
    lines = client.get(f"/oed-sets/{oed_set_id}/check-results").json()
    assert list(PASSED_TEXT) == list(RULES)
    sentences = {line["rule_id"]: line["passed_text"] for line in lines}
    assert all(sentences.values())
    assert not any("{" in text for text in sentences.values())
    assert sentences["SF01"] == f"All {len(REQUIRED_FIELDS)} required columns are in the file"


def test_only_sf01_lists_the_required_columns(client):
    oed_set_id = upload_sample(client, "loc_clean.csv")
    lines = client.get(f"/oed-sets/{oed_set_id}/check-results").json()
    required = {line["rule_id"]: line["required_columns"] for line in lines}
    assert required["SF01"] == REQUIRED_FIELDS
    assert all(columns == [] for rule_id, columns in required.items() if rule_id != "SF01")


def test_a_rule_with_nothing_to_check_is_not_applicable(client):
    """A file with no date columns: SF08 has nothing to check, so its result is Not applicable."""
    rows = list(csv.reader(io.StringIO((TESTDATA / "loc_clean.csv").read_text(encoding="utf-8"))))
    keep = [i for i, name in enumerate(rows[0]) if "Date" not in name]
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([[r[i] for i in keep] for r in rows])
    response = client.post(
        "/oed-sets", files={"file": ("loc_no_dates.csv", out.getvalue().encode(), "text/csv")}
    )
    lines = client.get(f"/oed-sets/{response.json()['oed_set_id']}/check-results").json()
    sf08 = next(line for line in lines if line["rule_id"] == "SF08")
    assert sf08["result"] == "Not applicable"
    assert sf08["fields"] == []
    assert {line["result"] for line in lines if line["rule_id"] != "SF08"} == {"Passed"}


def test_a_check_skipped_because_the_file_was_stopped_is_marked_whole_file(client):
    stopped = client.get(f"/oed-sets/{upload_sample(client, 'loc_fl02_header_only.csv')}/check-results").json()
    assert {line["rule_id"] for line in stopped if line["whole_file"]} == {
        "FL04", "FL05", "SF01", "SF02", "SF04", "SF05", "SF07a", "SF08"
    }
    blocked_rows = client.get(f"/oed-sets/{upload_sample(client, 'loc_row_errors.csv')}/check-results").json()
    assert not any(line["whole_file"] for line in blocked_rows)  # SF05 is Not run, but on rows


def test_every_rule_has_its_fixed_wording_for_the_screen(client):
    from exposure_check.wording import WORDING

    lines = client.get(f"/oed-sets/{upload_sample(client, 'loc_row_errors.csv')}/check-results").json()
    for line in lines:
        wording = WORDING[line["rule_id"]]
        assert (line["root_cause"], line["impact"], line["next_step"]) == (
            wording.root_cause,
            wording.impact,
            wording.next_step,
        )
