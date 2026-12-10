import pytest
from helpers import ALL_FILES, assert_rule_matches_answer_key, run_file


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_fl04_matches_answer_key(file_name):
    assert_rule_matches_answer_key("FL04", file_name)


@pytest.mark.parametrize(
    "file_name", ["loc_fl04_duplicate_column.csv", "loc_fl04_exact_duplicate_column.csv"]
)
def test_fl04_message_names_the_field(file_name):
    result = next(r for r in run_file(file_name) if r.rule_id == "FL04")
    assert result.message == f"{file_name} has two columns for BuildingTIV."
