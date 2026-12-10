"""The results table (section 5 of the requirements) and the one-line-per-rule summary."""

from collections import Counter
from dataclasses import dataclass

from .rules import RULES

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


def not_run(file: str, rule_id: str, blocked_by: str, **details) -> Result:
    message = f"Not run: blocked by {blocked_by} ({RULES[blocked_by].defect})"
    return make_result(
        file, rule_id, result=NOT_RUN, blocked_by=blocked_by, message=message, **details
    )


@dataclass(frozen=True)
class RuleSummary:
    rule_id: str
    result: str
    severity: str
    counts: dict[str, int]
    messages: list[str]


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
        summaries.append(
            RuleSummary(
                rule_id,
                overall,
                rule.severity,
                {s: counts[s] for s in (FAILED, NOT_RUN, NOT_APPLICABLE, PASSED)},
                messages,
            )
        )
    return summaries
