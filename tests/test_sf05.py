import pytest
from helpers import ALL_FILES, assert_rule_matches_answer_key, planted_errors, run_file


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_sf05_matches_answer_key(file_name):
    assert_rule_matches_answer_key("SF05", file_name)


def test_sf05_finds_exactly_the_planted_errors():
    found = {
        ("loc_row_errors.csv", r.row, r.field, r.rule_id)
        for r in run_file("loc_row_errors.csv")
        if r.rule_id == "SF05" and r.result == "Failed"
    }
    assert found == {
        e for e in planted_errors() if e[0] == "loc_row_errors.csv" and e[3] == "SF05"
    }


def test_sf05_message():
    result = next(
        r
        for r in run_file("loc_row_errors.csv")
        if r.rule_id == "SF05" and r.field == "Latitude" and r.result == "Failed"
    )
    assert result.message == (
        "1 values in Latitude fall outside the OED range -90 to 90."
    )


def test_sf05_is_not_run_on_values_that_failed_sf04():
    blocked = [
        r for r in run_file("loc_row_errors.csv") if r.rule_id == "SF05" and r.result == "Not run"
    ]
    assert {r.row for r in blocked} == {5, 6, 7, 8}
    assert {r.message for r in blocked} == {
        (
            "Not run on 4 values in BuildingTIV, ContentsTIV, OtherTIV, YearBuilt: "
            "blocked by SF04 (Wrong data type)"
        )
    }
