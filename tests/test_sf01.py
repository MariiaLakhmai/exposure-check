import pytest
from helpers import ALL_FILES, assert_rule_matches_answer_key, run_file


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_sf01_matches_answer_key(file_name):
    assert_rule_matches_answer_key("SF01", file_name)


def test_sf01_message_names_the_missing_field():
    failed = [
        r
        for r in run_file("loc_sf01_missing_column.csv")
        if r.rule_id == "SF01" and r.result == "Failed"
    ]
    assert [r.message for r in failed] == [
        (
            "Required column LocCurrency is missing from loc_sf01_missing_column.csv. "
            "Checks that depend on it were not run."
        )
    ]
