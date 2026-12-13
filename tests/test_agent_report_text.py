"""The fixed wording in the code is the wording in section 10 of the requirements."""

import re

from helpers import TESTDATA

from exposure_check.agent.report_text import WORDING


def wording_table() -> dict[str, tuple[str, ...]]:
    requirements = TESTDATA.parent / "docs" / "requirements" / "F3-slice1.md"
    section = requirements.read_text(encoding="utf-8").split("### Fixed wording per rule")[1]
    table = section.split("\n### ")[0]
    rows = re.findall(r"^\| ((?:FL|SF)\w+) \| (.+?) \| (.+?) \| (.+?) \|$", table, re.MULTILINE)
    return {rule_id: (cause, impact, nxt) for rule_id, cause, impact, nxt in rows}


def test_the_code_wording_matches_the_requirements_table():
    assert wording_table() == {rule_id: tuple(w) for rule_id, w in WORDING.items()}
