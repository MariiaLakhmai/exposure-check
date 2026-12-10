import pytest
from helpers import ALL_FILES, assert_rule_matches_answer_key, planted_errors, run_file


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_sf04_matches_answer_key(file_name):
    assert_rule_matches_answer_key("SF04", file_name)


def test_sf04_finds_exactly_the_planted_errors():
    found = {
        ("loc_row_errors.csv", r.row, r.field, r.rule_id)
        for r in run_file("loc_row_errors.csv")
        if r.rule_id == "SF04" and r.result == "Failed"
    }
    assert found == {
        e for e in planted_errors() if e[0] == "loc_row_errors.csv" and e[3] == "SF04"
    }


def test_sf04_message():
    result = next(
        r
        for r in run_file("loc_row_errors.csv")
        if r.rule_id == "SF04" and r.field == "BuildingTIV" and r.result == "Failed"
    )
    assert result.message == (
        "1 values in BuildingTIV are not valid number (e.g. '£260000')."
    )
