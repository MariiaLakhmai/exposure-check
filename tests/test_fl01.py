import pytest
from helpers import ALL_FILES, assert_rule_matches_answer_key, run_file


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_fl01_matches_answer_key(file_name):
    assert_rule_matches_answer_key("FL01", file_name)


def test_fl01_message_counts_bad_rows_and_gives_first_line():
    first = run_file("loc_fl01_ragged_rows.csv")[0]
    assert first.message == (
        "Cannot read loc_fl01_ragged_rows.csv: 2 malformed rows (first at line 3)."
    )
