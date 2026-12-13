"""The file type rule (section 14): worked out from the column names alone."""

import pytest
from helpers import ALL_FILES, TESTDATA

from exposure_check.file_type import detect_file_type, file_type_of
from exposure_check.reader import read_csv


def test_reins_type_means_reins_info():
    assert detect_file_type(["ReinsNumber", "ReinsType", "ReinsName"]) == "ReinsInfo"


def test_reins_type_beats_every_other_column():
    assert detect_file_type(["PolNumber", "LocNumber", "ReinsNumber", "ReinsType"]) == "ReinsInfo"


def test_reins_number_without_reins_type_means_reins_scope():
    assert detect_file_type(["ReinsNumber", "ReinsTag"]) == "ReinsScope"


def test_reins_scope_beats_account_and_location_columns():
    assert detect_file_type(["PolNumber", "LocNumber", "ReinsNumber"]) == "ReinsScope"


def test_pol_number_means_account():
    assert detect_file_type(["AccNumber", "PolNumber"]) == "Account"


def test_account_beats_location():
    assert detect_file_type(["PolNumber", "LocNumber"]) == "Account"


def test_loc_number_means_location():
    assert detect_file_type(["LocNumber", "AccNumber", "CountryCode"]) == "Location"


@pytest.mark.parametrize("header", [[], ["AccNumber"], ["Name", "Value"], ["Loc Number"]])
def test_no_match_means_unknown(header):
    assert detect_file_type(header) == "unknown"


def test_capitals_and_surrounding_spaces_are_ignored():
    assert detect_file_type([" locnumber "]) == "Location"
    assert detect_file_type(["POLNUMBER"]) == "Account"
    assert detect_file_type(["  reinsNumber", "REINSTYPE"]) == "ReinsInfo"


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_every_readable_test_file_is_a_location_file_or_unknown(file_name):
    header = read_csv((TESTDATA / file_name).read_bytes()).header
    assert detect_file_type(header) in {"Location", "unknown"}


def test_an_unreadable_file_is_unknown():
    assert detect_file_type(read_csv(b"a,b\n1\n").header) == "unknown"


# The setting
def test_the_rule_is_off_by_default(monkeypatch):
    monkeypatch.delenv("FILE_TYPE_DETECTION", raising=False)
    monkeypatch.setattr("exposure_check.file_type.ENV_FILE", "/nonexistent/.env")
    assert file_type_of(["PolNumber"]) == "Location"
    assert file_type_of([]) == "Location"


def test_when_off_every_file_is_stored_as_location(monkeypatch):
    monkeypatch.setenv("FILE_TYPE_DETECTION", "off")
    assert file_type_of(["ReinsType"]) == "Location"


def test_when_on_the_rule_decides_including_unknown(monkeypatch):
    monkeypatch.setenv("FILE_TYPE_DETECTION", " ON ")
    assert file_type_of(["PolNumber"]) == "Account"
    assert file_type_of(["Name"]) == "unknown"
    assert file_type_of([]) == "unknown"
