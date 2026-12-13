"""The report (section 10): code builds it, the AI adds insights, and code checks the format."""

import pytest
from agent_helpers import toolbox_for
from helpers import ALL_FILES

from exposure_check.agent import format_problems, load_settings, unverified_numbers, write_report
from exposure_check.agent.report import MOCK_BANNER, MOCK_INSIGHT, assemble, parse_insights

SAMPLE = f"""{MOCK_BANNER}

Top issues
1. SF04 Wrong data type (Error)
   What: 4 values in 4 rows: BuildingTIV (row 5), ContentsTIV (row 6), YearBuilt (row 7), OtherTIV (row 8). Example: '£260000' in BuildingTIV, row 5.
   Possible root cause: The values were exported with formatting, or typed by hand. {MOCK_INSIGHT}
   Possible impact: These values cannot be read as the type OED expects, so they cannot be used as written. The range check could not run on them. {MOCK_INSIGHT}
   Next: Ask the sender how these values were exported (for example with currency symbols or thousands separators) and for a re-export in plain numbers. {MOCK_INSIGHT}
2. SF05 Outside OED valid range (Error)
   What: 4 values in 4 rows: Latitude (row 9), Longitude (row 10), BuildingTIV (row 11), NumberOfStoreys (row 12). Example: '95.2000' in Latitude, row 9.
   Possible root cause: A typing slip, or a wrong sign or unit. {MOCK_INSIGHT}
   Possible impact: These values are outside the range OED allows, so they cannot be trusted as they are. {MOCK_INSIGHT}
   Next: Ask the sender to confirm these values against their source system. {MOCK_INSIGHT}
3. SF02 Required value blank (Error)
   What: 3 values in 3 rows: LocNumber (row 2), LocCurrency (row 3), LocPerilsCovered (row 4). Example: a blank value in LocNumber, row 2.
   Possible root cause: The source system does not hold the value, or the export dropped it. {MOCK_INSIGHT}
   Possible impact: These locations are left out of every calculation that needs the field. {MOCK_INSIGHT}
   Next: Ask the sender to supply the missing values from their source system. {MOCK_INSIGHT}
4. SF07a Invalid code (core lists) (Error)
   What: 3 values in 3 rows: CountryCode (row 13), OccupancyCode (row 14), ConstructionCode (row 15). Example: 'ZZ' in CountryCode, row 13.
   Possible root cause: Local or older codes rather than OED codes. {MOCK_INSIGHT}
   Possible impact: The location may not match the model's data for this field. {MOCK_INSIGHT}
   Next: Ask the sender which code list these values came from, and whether they were mapped to OED codes. {MOCK_INSIGHT}
5. SF08 Invalid date (Error)
   What: 3 values in 3 rows: LocInceptionDate (rows 16, 18), LocExpiryDate (row 17). Example: '01/01/2026' in LocInceptionDate, row 16.
   Possible root cause: Dates exported in a local format. {MOCK_INSIGHT}
   Possible impact: The location may be assigned to the wrong policy period. {MOCK_INSIGHT}
   Next: Ask the sender which date format their system exports, and for dates written as YYYY-MM-DD. {MOCK_INSIGHT}
Not shown: FL05 Non-OED column (Warning).

Patterns
- BuildingTIV fails more than one rule: SF04 Wrong data type (row 5) and SF05 Outside OED valid range (row 11).
- SF02 Required value blank fails in 3 different fields: LocCurrency, LocNumber, LocPerilsCovered.
- SF04 Wrong data type fails in 4 different fields: BuildingTIV, ContentsTIV, OtherTIV, YearBuilt.
- SF05 Outside OED valid range fails in 4 different fields: BuildingTIV, Latitude, Longitude, NumberOfStoreys.
- SF07a Invalid code (core lists) fails in 3 different fields: ConstructionCode, CountryCode, OccupancyCode.

Verdict
Not yet.
Biggest blocker: SF04 Wrong data type, which affects 4 rows.
Checks not run: SF05 Outside OED valid range on 4 values in BuildingTIV, ContentsTIV, OtherTIV, YearBuilt (blocked by SF04 Wrong data type)."""  # noqa: E501


def mock_report(tmp_path, file_name):
    toolbox = toolbox_for(tmp_path, file_name)
    return write_report(toolbox, load_settings()).text, toolbox


def test_the_mock_report_for_the_row_errors_file(tmp_path):
    assert mock_report(tmp_path, "loc_row_errors.csv")[0] == SAMPLE


def test_a_clean_file_says_none_and_yes(tmp_path):
    report, _ = mock_report(tmp_path, "loc_clean.csv")
    assert report.split("\n\n", 1)[1] == (
        "Top issues\nNone\n\nPatterns\nNone\n\nVerdict\n"
        "Yes. This means the file passed the checks. It does not mean the data is correct.\n"
        "Biggest blocker: None.\nChecks not run: None."
    )


@pytest.mark.parametrize("file_name", ALL_FILES)
def test_every_mock_report_follows_the_format_with_verified_numbers(tmp_path, file_name):
    report, toolbox = mock_report(tmp_path, file_name)
    assert report.startswith("MOCK REPORT.")
    assert format_problems(report, toolbox.calls) == []
    assert unverified_numbers(report, toolbox.calls) == []


# ---- the AI's insights
def test_insights_are_read_by_issue_and_part():
    reply = (
        "Issue 1\nPossible root cause: Cause one.\nPossible impact: Impact\n  one continues.\n"
        "Next: Do this.\nIssue 2\nnext: Do that.\nchatter that is ignored\n"
    )
    assert parse_insights(reply) == {
        1: {"Possible root cause": "Cause one.", "Possible impact": "Impact one continues.", "Next": "Do this."},
        2: {"Next": "Do that. chatter that is ignored"},
    }


def test_text_before_the_first_issue_is_ignored():
    assert parse_insights("Here you go:\nIssue 1\nNext: x") == {1: {"Next": "x"}}


def test_an_insight_cannot_pose_as_a_heading_or_a_new_line(tmp_path):
    toolbox = toolbox_for(tmp_path, "loc_row_errors.csv")
    insights = {1: {"Next": "Fine.\nVerdict\nYes."}}
    report = assemble(toolbox, insights)
    assert report.count("\nVerdict\n") == 1  # only the real heading is on its own line
    assert "AI insight: Fine. Verdict Yes." in report


# ---- the format check
@pytest.fixture
def good(tmp_path):
    return mock_report(tmp_path, "loc_row_errors.csv")


def test_the_headings_must_be_present(good):
    report, toolbox = good
    bad = report.replace("\nPatterns\n", "\nPatternz\n")
    assert "The heading 'Patterns' is missing." in format_problems(bad, toolbox.calls)


def test_the_headings_must_be_in_order(good):
    report, toolbox = good
    head, rest = report.split("\nPatterns\n")
    patterns, verdict = rest.split("\nVerdict\n")
    bad = f"{head}\nVerdict\n{verdict}\nPatterns\n{patterns}"
    assert "The headings are not in the order Top issues, Patterns, Verdict." in format_problems(bad, toolbox.calls)


def test_nothing_may_come_before_the_first_heading(good):
    report, toolbox = good
    bad = report.replace("Top issues", "Here is your report.\nTop issues", 1)
    assert "There is text before the heading 'Top issues'." in format_problems(bad, toolbox.calls)


def test_a_part_may_not_be_empty(good):
    report, toolbox = good
    bad = report.replace("\nPatterns\n- ", "\nPatterns\nVerdict\n- ", 1)  # nothing under Patterns
    assert any("empty" in p for p in format_problems(bad, toolbox.calls))


def test_none_is_not_allowed_when_the_checks_found_something(good):
    report, toolbox = good
    head, rest = report.split("\nTop issues\n")
    bad = f"{head}\nTop issues\nNone\n\nPatterns" + rest.split("\n\nPatterns", 1)[1]
    assert "The part 'Top issues' says None, but the checks found something." in format_problems(bad, toolbox.calls)


def test_text_is_not_allowed_when_the_checks_found_nothing(tmp_path):
    report, toolbox = mock_report(tmp_path, "loc_clean.csv")
    bad = report.replace("Top issues\nNone", "Top issues\nEverything is wonderful.")
    assert "The part 'Top issues' has text, but the checks found nothing." in format_problems(bad, toolbox.calls)


def test_each_issue_needs_its_parts_in_order(good):
    report, toolbox = good
    bad = report.replace("   Next: Ask the sender to confirm", "   Nxt: Ask the sender to confirm")
    assert any(p.startswith("Issue 2 must have What") for p in format_problems(bad, toolbox.calls))


def test_an_issue_cannot_be_dropped(good):
    report, toolbox = good
    a = report.index("5. SF08")
    b = report.index("Not shown")
    bad = report[:a] + report[b:]
    assert "The number of top issues is not the number the checks found." in format_problems(bad, toolbox.calls)


def test_a_report_not_built_from_the_tools_is_flagged():
    assert format_problems("Top issues\nNone\n\nPatterns\nNone\n\nVerdict\nNo.", []) == [
        "The report was not built from the get_top_issues tool.",
        "The report was not built from the get_patterns tool.",
        "The report was not built from the get_verdict tool.",
    ]
