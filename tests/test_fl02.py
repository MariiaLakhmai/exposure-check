import pytest
from helpers import ALL_FILES, assert_rule_matches_answer_key, run_file


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_fl02_matches_answer_key(file_name):
    assert_rule_matches_answer_key("FL02", file_name)


def test_fl02_message():
    result = next(r for r in run_file("loc_fl02_header_only.csv") if r.rule_id == "FL02")
    assert result.message == "loc_fl02_header_only.csv contains no rows."
