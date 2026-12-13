"""Read the expected results from testdata/answer_key.md, so tests never retype them."""

import re
from dataclasses import dataclass, field
from pathlib import Path

from exposure_check.engine import run_checks
from exposure_check.results import FAILED, NOT_RUN, PASSED, summarise

TESTDATA = Path(__file__).parent.parent / "testdata"
ANSWER_KEY = (TESTDATA / "answer_key.md").read_text(encoding="utf-8")
ALL_FILES = sorted(p.name for p in TESTDATA.glob("*.csv"))


def run_file(name: str):
    return run_checks(name, (TESTDATA / name).read_bytes())


def rule_names() -> dict[str, str]:
    """Rule ID -> the Defect column in section 3 of the requirements."""
    requirements = TESTDATA.parent / "docs" / "requirements" / "F3-slice1.md"
    section = requirements.read_text(encoding="utf-8").split("## 3. Rules in this slice")[1]
    table = section.split("\n## ")[0]
    return dict(re.findall(r"^\| ((?:FL|SF)\w+) \| ([^|]+?) \|", table, re.MULTILINE))


def upload_sample(client, file_name: str) -> int:
    """Choose a sample file through the API and return the oed_set_id."""
    return client.post("/oed-sets", data={"sample": file_name}).json()["oed_set_id"]


@dataclass
class Expected:
    result: str
    failed_rows: set[int] = field(default_factory=set)
    failed_lines: set[int] = field(default_factory=set)
    failed_fields: set[str] = field(default_factory=set)
    blocked_by: str = ""
    blocked_rows: set[int] = field(default_factory=set)
    blocked_fields: set[str] = field(default_factory=set)


def _numbers(text: str) -> set[int]:
    return {int(n) for n in re.findall(r"\d+", text)}


def parse_expected(text: str) -> Expected:
    if m := re.fullmatch(r"Not run \((\w+)\)", text):
        return Expected(NOT_RUN, blocked_by=m[1])
    if m := re.fullmatch(
        r"Passed on the other (?:required|code) fields\. Not run \((\w+)\) for (\w+)", text
    ):
        return Expected(NOT_RUN, blocked_by=m[1], blocked_fields={m[2]})
    if text == "Passed":
        return Expected(PASSED)
    if text == "Failed":
        return Expected(FAILED)
    if m := re.fullmatch(r"Failed: \d+ malformed rows, lines (.+)", text):
        return Expected(FAILED, failed_lines=_numbers(m[1]))
    if m := re.fullmatch(r"Failed: rows ([\d, ]+)(?:\. Not run \((\w+)\) on rows ([\d, ]+))?", text):
        return Expected(
            FAILED,
            failed_rows=_numbers(m[1]),
            blocked_by=m[2] or "",
            blocked_rows=_numbers(m[3] or ""),
        )
    if m := re.fullmatch(r"Failed: (?:column )?(\w+)", text):
        return Expected(FAILED, failed_fields={m[1]})
    raise ValueError(f"Cannot understand answer key entry: {text}")


def expected_by_file() -> dict[str, dict[str, Expected]]:
    section = ANSWER_KEY.split("## Expected result of every rule, by file")[1]
    expected = {}
    for block in section.split("\n### ")[1:]:
        name, *lines = block.splitlines()
        if not name.endswith(".csv"):
            continue
        rows = [re.fullmatch(r"\| ([FS]\w+) \| (.+) \|", line) for line in lines]
        expected[name] = {m[1]: parse_expected(m[2]) for m in rows if m}
    return expected


def planted_errors() -> set[tuple[str, int, str, str]]:
    """(file, data row, field, rule) for every row-level error in the answer key."""
    pattern = r"^\| (\S+\.csv) \| (\d+) \| \d+ \| (\w+) \| (SF\w+) \|"
    return {
        (file, int(row), fld, rule)
        for file, row, fld, rule in re.findall(pattern, ANSWER_KEY, re.MULTILINE)
    }


def assert_rule_matches_answer_key(rule_id: str, file_name: str):
    expected = expected_by_file()[file_name][rule_id]
    results = run_file(file_name)
    mine = [r for r in results if r.rule_id == rule_id]
    failed = [r for r in mine if r.result == FAILED]
    blocked = [r for r in mine if r.result == NOT_RUN]

    summary = next(s for s in summarise(results) if s.rule_id == rule_id)
    assert summary.result == expected.result
    assert {r.row for r in failed if r.row is not None and rule_id != "FL01"} == expected.failed_rows
    assert {r.line for r in failed if r.line is not None} == expected.failed_lines
    if expected.failed_fields:
        assert {r.field for r in failed} == expected.failed_fields
    if expected.result == PASSED:
        assert not failed and not blocked
    if expected.blocked_by:
        assert {r.blocked_by for r in blocked} == {expected.blocked_by}
    else:
        assert not blocked
    if expected.blocked_rows:
        assert {r.row for r in blocked} == expected.blocked_rows
    if expected.blocked_fields:
        assert {r.field for r in blocked} == expected.blocked_fields
