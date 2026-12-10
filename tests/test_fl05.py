import pytest
from helpers import ALL_FILES, assert_rule_matches_answer_key, run_file


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_fl05_matches_answer_key(file_name):
    assert_rule_matches_answer_key("FL05", file_name)


def test_fl05_message_names_the_column():
    result = next(r for r in run_file("loc_row_errors.csv") if r.rule_id == "FL05")
    assert result.severity == "Warning"
    assert result.message == "Column 'BrokerNotes' is not an OED field and was ignored."
