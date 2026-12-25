"""The check results (section 5 of the requirements) and the one-line-per-rule summary."""

from collections import Counter
from dataclasses import dataclass, replace

from .rules import DESCRIPTIONS, PASSED_TEXT, RULES
from .spec import REQUIRED_FIELDS
from .wording import WORDING

PASSED = "Passed"
FAILED = "Failed"
NOT_RUN = "Not run"
NOT_APPLICABLE = "Not applicable"


@dataclass(frozen=True)
class Result:
    file: str
    rule_id: str
    field: str = ""
    row: int | None = None  # data row: 1 is the first row under the header
    line: int | None = None  # FL01 only: 1 is the header
    result: str = PASSED
    severity: str = ""
    blocked_by: str = ""
    value: str = ""
    message: str = ""


def make_result(file: str, rule_id: str, **details) -> Result:
    return Result(file=file, rule_id=rule_id, severity=RULES[rule_id].severity, **details)


def not_run_message(blocked_by: str, skipped: str = "") -> str:
    on = f" on {skipped}" if skipped else ""
    return f"Not run{on}: blocked by {blocked_by} ({RULES[blocked_by].defect})"


def not_run(file: str, rule_id: str, blocked_by: str, **details) -> Result:
    return make_result(
        file,
        rule_id,
        result=NOT_RUN,
        blocked_by=blocked_by,
        message=not_run_message(blocked_by),
        **details,
    )


def count_skipped_values(results: list[Result]) -> list[Result]:
    """Add to one rule's Not run messages how many values were skipped, and in which fields.

    When the whole file was stopped there are no values to count, so the message stays short.
    """
    skipped: dict[str, list[str]] = {}  # blocking rule -> field of each skipped value
    for r in results:
        if r.result == NOT_RUN and r.row is not None:
            skipped.setdefault(r.blocked_by, []).append(r.field)
    messages = {
        blocker: not_run_message(
            blocker, f"{len(fields)} values in {', '.join(sorted(set(fields)))}"
        )
        for blocker, fields in skipped.items()
    }
    return [
        replace(r, message=messages[r.blocked_by])
        if r.result == NOT_RUN and r.row is not None
        else r
        for r in results
    ]


@dataclass(frozen=True)
class RuleSummary:
    rule_id: str
    rule_name: str
    result: str
    severity: str
    counts: dict[str, int]
    messages: list[str]
    description: str
    fields: list[str]  # the fields that failed, by the first row each fails in
    passed_text: str  # a short sentence for the screen when the rule passed
    required_columns: list[str]  # SF01 only: the columns it checks for
    root_cause: str  # the fixed wording for the rule, for the screen
    impact: str
    next_step: str
    whole_file: bool  # skipped as a whole (the file was stopped): no row numbers, so no counts


def summarise(results: list[Result]) -> list[RuleSummary]:
    """One result per rule: Failed beats Not run, which beats Passed."""
    summaries = []
    for rule_id, rule in RULES.items():
        mine = [r for r in results if r.rule_id == rule_id]
        if not mine:
            continue
        counts = Counter(r.result for r in mine)
        overall = next(
            s for s in (FAILED, NOT_RUN, PASSED, NOT_APPLICABLE) if counts[s]
        )
        messages = list(
            dict.fromkeys(r.message for r in mine if r.result in (FAILED, NOT_RUN))
        )
        by_row = sorted(
            (r for r in mine if r.result == FAILED and r.field),
            key=lambda r: (r.row is None, r.row or 0),
        )
        failed_fields = list(dict.fromkeys(r.field for r in by_row))
        summaries.append(
            RuleSummary(
                rule_id,
                rule.defect,
                overall,
                rule.severity,
                {s: counts[s] for s in (FAILED, NOT_RUN, NOT_APPLICABLE, PASSED)},
                messages,
                DESCRIPTIONS[rule_id],
                failed_fields,
                PASSED_TEXT[rule_id].format(required=len(REQUIRED_FIELDS)),
                list(REQUIRED_FIELDS) if rule_id == "SF01" else [],
                WORDING[rule_id].root_cause,
                WORDING[rule_id].impact,
                WORDING[rule_id].next_step,
                overall == NOT_RUN and all(r.row is None for r in mine),
            )
        )
    return summaries
