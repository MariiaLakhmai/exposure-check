import pytest
from helpers import ALL_FILES, assert_rule_matches_answer_key, planted_errors, run_file


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_sf08_matches_answer_key(file_name):
    assert_rule_matches_answer_key("SF08", file_name)


def test_sf08_finds_exactly_the_planted_errors():
    found = {
        ("loc_row_errors.csv", r.row, r.field, r.rule_id)
        for r in run_file("loc_row_errors.csv")
        if r.rule_id == "SF08" and r.result == "Failed"
    }
    assert found == {
        e for e in planted_errors() if e[0] == "loc_row_errors.csv" and e[3] == "SF08"
    }


def test_sf08_message():
    result = next(
        r
        for r in run_file("loc_row_errors.csv")
        if r.rule_id == "SF08" and r.field == "LocExpiryDate" and r.result == "Failed"
    )
    assert result.message == (
        "1 values in LocExpiryDate are not valid YYYY-MM-DD dates."
    )
