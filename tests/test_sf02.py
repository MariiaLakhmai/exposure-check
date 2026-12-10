import pytest
from helpers import ALL_FILES, assert_rule_matches_answer_key, planted_errors, run_file


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_sf02_matches_answer_key(file_name):
    assert_rule_matches_answer_key("SF02", file_name)


def test_sf02_finds_exactly_the_planted_errors():
    for file_name in ["loc_row_errors.csv", "loc_null_and_na.csv"]:
        found = {
            (file_name, r.row, r.field, r.rule_id)
            for r in run_file(file_name)
            if r.rule_id == "SF02" and r.result == "Failed"
        }
        assert found == {e for e in planted_errors() if e[0] == file_name and e[3] == "SF02"}


def test_sf02_message_and_value_are_kept_as_written():
    result = next(
        r
        for r in run_file("loc_null_and_na.csv")
        if r.rule_id == "SF02" and r.field == "LocCurrency" and r.result == "Failed"
    )
    assert result.value == "NULL"
    assert result.message == (
        "1 rows in loc_null_and_na.csv have no LocCurrency (required). "
        "These rows are excluded from calculations that need LocCurrency."
    )
