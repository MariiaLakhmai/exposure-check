import pytest
from helpers import ALL_FILES, assert_rule_matches_answer_key, planted_errors, run_file


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_sf07a_matches_answer_key(file_name):
    assert_rule_matches_answer_key("SF07a", file_name)


def test_sf07a_finds_exactly_the_planted_errors():
    found = {
        ("loc_row_errors.csv", r.row, r.field, r.rule_id)
        for r in run_file("loc_row_errors.csv")
        if r.rule_id == "SF07a" and r.result == "Failed"
    }
    assert found == {
        e for e in planted_errors() if e[0] == "loc_row_errors.csv" and e[3] == "SF07a"
    }


def test_sf07a_message():
    result = next(
        r
        for r in run_file("loc_row_errors.csv")
        if r.rule_id == "SF07a" and r.field == "CountryCode" and r.result == "Failed"
    )
    assert result.message == (
        "1 rows use CountryCode codes not in OED 5.0.0: ZZ."
    )


def test_sf07a_accepts_na_as_namibia():
    results = [r for r in run_file("loc_null_and_na.csv") if r.rule_id == "SF07a"]
    assert next(r for r in results if r.value == "NA").result == "Passed"
