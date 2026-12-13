"""The facts behind the report: the top issues, the patterns and the verdict.

All of it is counted and decided here, in code. The AI never works any of it out.
"""

from collections import defaultdict

from ..results import FAILED, NOT_RUN, Result, summarise
from ..rules import RULES
from .report_text import WORDING

MAX_ISSUES = 5
MAX_EXAMPLES = 3
MAX_MESSAGES = 5  # most messages quoted for a rule that fails the whole file
MIN_FIELDS_FOR_A_PATTERN = 3
MAX_PATTERNS = 10
SEVERITIES = ("Blocking", "Error", "Warning")
RUN_ORDER = list(RULES)


def name(rule_id: str) -> str:
    return f"{rule_id} {RULES[rule_id].defect}"


def count(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def rows_phrase(rows: list[int]) -> str:
    return f"{'row' if len(rows) == 1 else 'rows'} {', '.join(map(str, rows))}"


def join_and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def failed_by_rule(results: list[Result]) -> dict[str, list[Result]]:
    found: dict[str, list[Result]] = defaultdict(list)
    for r in results:
        if r.result == FAILED:
            found[r.rule_id].append(r)
    return found


def rows_of(lines: list[Result]) -> list[int]:
    return sorted({r.row for r in lines if r.row is not None})


def quoted(value: str) -> str:
    return f"'{value}'" if value.strip() else "a blank value"


# ---- top issues

def what_text(lines: list[Result]) -> tuple[str, list[dict]]:
    """The What line for one rule, and its example values."""
    rows = rows_of(lines)
    if not rows:  # the rule failed the file as a whole, not particular rows
        messages = list(dict.fromkeys(r.message for r in lines))
        text = " ".join(messages[:MAX_MESSAGES])
        if len(messages) > MAX_MESSAGES:
            text += f" And {len(messages) - MAX_MESSAGES} more."
        return text, []
    by_field: dict[str, list[int]] = defaultdict(list)
    for r in lines:
        by_field[r.field].append(r.row)
    fields = sorted(by_field, key=lambda f: (min(by_field[f]), f))
    where = ", ".join(f"{f} ({rows_phrase(sorted(set(by_field[f])))})" for f in fields)
    by_row = sorted((r for r in lines if r.row is not None), key=lambda r: (r.row, r.field))
    examples = [
        {"field": r.field, "row": r.row, "value": r.value} for r in by_row[:MAX_EXAMPLES]
    ]
    first = examples[0]
    text = (
        f"{count(len(lines), 'value')} in {count(len(rows), 'row')}: {where}. "
        f"Example: {quoted(first['value'])} in {first['field']}, row {first['row']}."
    )
    return text, examples


def top_issues(results: list[Result]) -> dict:
    """The failed rules, most serious first: severity, then rows affected, then run order."""
    found = failed_by_rule(results)
    ranked = sorted(
        found,
        key=lambda rule_id: (
            SEVERITIES.index(RULES[rule_id].severity),
            -len(rows_of(found[rule_id])),
            RUN_ORDER.index(rule_id),
        ),
    )
    issues = []
    for rank, rule_id in enumerate(ranked[:MAX_ISSUES], start=1):
        lines = found[rule_id]
        what, examples = what_text(lines)
        wording = WORDING[rule_id]
        issues.append(
            {
                "rank": rank,
                "rule": name(rule_id),
                "severity": RULES[rule_id].severity,
                "values_failed": len(lines),
                "rows_affected": len(rows_of(lines)),
                "what": what,
                "example_values": examples,
                "possible_root_cause": wording.root_cause,
                "possible_impact": wording.impact,
                "next": wording.next_step,
            }
        )
    return {
        "issues": issues,
        "not_shown": [f"{name(r)} ({RULES[r].severity})" for r in ranked[MAX_ISSUES:]],
    }


# ---- patterns

def patterns(results: list[Result]) -> dict:
    """Facts that suggest one cause behind several failures."""
    found = failed_by_rule(results)
    failed = [r for lines in found.values() for r in lines]
    found_patterns = []

    rules_in_row: dict[int, set[str]] = defaultdict(set)
    rules_in_field: dict[str, dict[str, set[int]]] = defaultdict(lambda: defaultdict(set))
    fields_of_rule: dict[str, set[str]] = defaultdict(set)
    for r in failed:
        if r.row is not None:
            rules_in_row[r.row].add(r.rule_id)
        if r.field:
            rules_in_field[r.field][r.rule_id]
            fields_of_rule[r.rule_id].add(r.field)
            if r.row is not None:
                rules_in_field[r.field][r.rule_id].add(r.row)

    def in_run_order(rule_ids) -> list[str]:
        return sorted(rule_ids, key=RUN_ORDER.index)

    for row in sorted(rules_in_row):
        if len(rules_in_row[row]) > 1:
            rules = join_and([name(x) for x in in_run_order(rules_in_row[row])])
            found_patterns.append(
                {"kind": "row fails several rules", "text": f"Row {row} fails more than one rule: {rules}."}
            )
    for field in sorted(rules_in_field):
        by_rule = rules_in_field[field]
        if len(by_rule) > 1:
            parts = [
                f"{name(x)} ({rows_phrase(sorted(by_rule[x]))})" if by_rule[x] else name(x)
                for x in in_run_order(by_rule)
            ]
            found_patterns.append(
                {
                    "kind": "field fails several rules",
                    "text": f"{field} fails more than one rule: {join_and(parts)}.",
                }
            )
    for rule_id in in_run_order(fields_of_rule):
        fields = sorted(fields_of_rule[rule_id])
        if len(fields) >= MIN_FIELDS_FOR_A_PATTERN:
            found_patterns.append(
                {
                    "kind": "rule fails in many fields",
                    "text": f"{name(rule_id)} fails in {len(fields)} different fields: "
                    f"{', '.join(fields)}.",
                }
            )
    return {
        "patterns": found_patterns[:MAX_PATTERNS],
        "not_listed": max(0, len(found_patterns) - MAX_PATTERNS),
    }


# ---- verdict

def checks_not_run_line(results: list[Result]) -> str:
    by_value: dict[tuple[str, str], list[Result]] = defaultdict(list)
    whole_file: dict[str, list[str]] = defaultdict(list)
    for r in results:
        if r.result != NOT_RUN:
            continue
        if r.row is not None:
            by_value[(r.rule_id, r.blocked_by)].append(r)
        else:
            whole_file[r.blocked_by].append(r.rule_id)
    parts = []
    for (rule_id, blocker), lines in sorted(by_value.items(), key=lambda i: RUN_ORDER.index(i[0][0])):
        fields = ", ".join(sorted({r.field for r in lines}))
        parts.append(
            f"{name(rule_id)} on {count(len(lines), 'value')} in {fields} "
            f"(blocked by {name(blocker)})"
        )
    for blocker, rule_ids in whole_file.items():
        names = ", ".join(name(x) for x in sorted(rule_ids, key=RUN_ORDER.index))
        parts.append(f"{names} (blocked by {name(blocker)})")
    return f"Checks not run: {'; '.join(parts)}." if parts else "Checks not run: None."


def verdict(results: list[Result]) -> dict:
    """Yes, not yet or no. Decided by this rule alone (section 10 of the requirements)."""
    found = failed_by_rule(results)
    failed = sorted(found, key=RUN_ORDER.index)
    blocking = [r for r in failed if RULES[r].severity == "Blocking"]
    errors = [r for r in failed if RULES[r].severity == "Error"]
    if blocking:
        answer, blocker = "no", blocking[0]
    elif errors:
        answer, blocker = "not yet", min(errors, key=lambda r: (-len(rows_of(found[r])), RUN_ORDER.index(r)))
    else:
        answer, blocker = "yes", None

    headline = {
        "no": "No.",
        "not yet": "Not yet.",
        "yes": "Yes. This means the file passed the checks. It does not mean the data is correct.",
    }[answer]
    if blocker is None:
        blocker_line = "Biggest blocker: None."
    else:
        rows = len(rows_of(found[blocker]))
        affects = f", which affects {count(rows, 'row')}" if rows else ""
        blocker_line = f"Biggest blocker: {name(blocker)}{affects}."
    return {
        "verdict": answer,
        "biggest_blocker": name(blocker) if blocker else None,
        "lines": [headline, blocker_line, checks_not_run_line(results)],
    }
