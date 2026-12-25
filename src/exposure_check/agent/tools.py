"""The agent's tools: defined once, used by every mode. They only read.

Each tool reads the saved results of one OED set, or the rule definitions. Every figure
the agent may want is counted here, so that it never has to calculate one.
"""

import json
from collections import Counter
from dataclasses import asdict

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from ..db import OedFile, OedSet, load_results
from ..results import FAILED, NOT_RUN, Result, summarise
from ..rules import DESCRIPTIONS, RULES
from .report_facts import patterns, top_issues, verdict

# Added to the check-results summary for the screen. The agent's tool does not return them.
SCREEN_ONLY = (
    "description",
    "fields",
    "passed_text",
    "required_columns",
    "root_cause",
    "impact",
    "next_step",
    "whole_file",
)

MAX_LINES = 100  # most lines one tool call lists; the counts always cover all of them

NO_INPUT = {"type": "object", "properties": {}, "additionalProperties": False}
RULE_INPUT = {
    "type": "object",
    "properties": {"rule_id": {"type": "string", "enum": list(RULES)}},
    "required": ["rule_id"],
    "additionalProperties": False,
}

DEFINITIONS = [
    {
        "name": "get_summary",
        "description": "The file checked, and for every rule its ID, name, overall result, "
        "severity, counts and messages. Also the totals for the whole file. Start here.",
        "input_schema": NO_INPUT,
    },
    {
        "name": "get_failures_by_field",
        "description": "For each field with failures: how many, from which rules and in "
        "which rows, most failures first. Also the rows with more than one failure. Use it "
        "to see where problems cluster.",
        "input_schema": NO_INPUT,
    },
    {
        "name": "get_failed_rows",
        "description": "The rows one rule failed, with field, value and message, and the "
        "rows it could not run on, with the rule that blocked it.",
        "input_schema": RULE_INPUT,
    },
    {
        "name": "get_top_issues",
        "description": "The failed rules, most serious first, up to 5. For each: what failed "
        "(fields, rows, an example), up to 3 example values, and the fixed wording for its "
        "possible root cause, possible impact and next step. Start here for a report.",
        "input_schema": NO_INPUT,
    },
    {
        "name": "get_patterns",
        "description": "Facts that may share a cause: rows that fail more than one rule, "
        "fields that fail more than one rule, and rules that fail in many different fields.",
        "input_schema": NO_INPUT,
    },
    {
        "name": "get_verdict",
        "description": "Whether the file can be used for modelling yet (yes, not yet or no), "
        "its biggest blocker, and the checks that were not run. Decided by code.",
        "input_schema": NO_INPUT,
    },
    {
        "name": "get_rule_definition",
        "description": "What one rule checks: its name, business rule, severity, the rules "
        "it depends on and its message.",
        "input_schema": RULE_INPUT,
    },
]


class ToolError(Exception):
    """A tool was called wrongly. The message goes back to the agent."""


class ToolBox:
    """The tools for one OED set. Remembers every call, to save with the report."""

    def __init__(self, engine: Engine, oed_set_id: int):
        self.engine = engine
        self.oed_set_id = oed_set_id
        self.calls: list[dict] = []

    def call(self, name: str, arguments: dict) -> str:
        """Run one tool and return its output as text."""
        try:
            output = self._run(name, arguments)
        except ToolError as error:
            self.calls.append({"tool": name, "input": arguments, "error": str(error)})
            raise
        self.calls.append({"tool": name, "input": arguments, "output": output})
        return json.dumps(output, ensure_ascii=False)

    def _run(self, name: str, arguments: dict) -> dict:
        if name not in {d["name"] for d in DEFINITIONS}:
            raise ToolError(f"There is no tool called {name}.")
        rule_id = arguments.get("rule_id")
        if name in ("get_failed_rows", "get_rule_definition") and rule_id not in RULES:
            raise ToolError(f"rule_id must be one of: {', '.join(RULES)}.")
        if name == "get_rule_definition":
            return rule_definition(rule_id)
        with Session(self.engine) as session:
            oed_set = session.get(OedSet, self.oed_set_id)
            results = load_results(session, self.oed_set_id)
            if name == "get_summary":
                return summary(oed_set.files[0], results)  # slice 1: one file
        if name == "get_top_issues":
            return top_issues(results)
        if name == "get_patterns":
            return patterns(results)
        if name == "get_verdict":
            return verdict(results)
        if name == "get_failures_by_field":
            return failures_by_field(results)
        return failed_rows(rule_id, results)


def with_name(rule_id: str) -> str:
    return f"{rule_id} {RULES[rule_id].defect}"


def summary(oed_file: OedFile, results: list[Result]) -> dict:
    rules = summarise(results)
    failed = [r for r in results if r.result == FAILED]
    return {
        "file": oed_file.file_name,
        "data_rows_in_file": oed_file.row_count,  # null: the file could not be read
        "totals": {
            "rules": len(rules),
            "rules_failed": sum(r.result == FAILED for r in rules),
            "rules_not_run": sum(r.result == NOT_RUN for r in rules),
            "rules_passed": sum(r.result == "Passed" for r in rules),
            "failed_findings": len(failed),
            "rows_with_a_failure": len({r.row for r in failed if r.row is not None}),
        },
        "rules": [{k: v for k, v in asdict(r).items() if k not in SCREEN_ONLY} for r in rules],
    }


def failures_by_field(results: list[Result]) -> dict:
    failed = [r for r in results if r.result == FAILED]
    fields: dict[str, list[Result]] = {}
    for r in failed:
        if r.field:
            fields.setdefault(r.field, []).append(r)
    per_row = Counter(r.row for r in failed if r.row is not None)
    return {
        "fields": [
            {
                "field": name,
                "failures": len(lines),
                "rules": sorted({with_name(r.rule_id) for r in lines}),
                "rows": sorted({r.row for r in lines if r.row is not None})[:MAX_LINES],
            }
            for name, lines in sorted(fields.items(), key=lambda f: (-len(f[1]), f[0]))
        ],
        "fields_with_failures": len(fields),
        # Counted here so the agent never has to work out "the other N fields".
        "number_of_fields_by_failure_count": [
            {"failures_each": n, "number_of_fields": count}
            for n, count in sorted(Counter(map(len, fields.values())).items(), reverse=True)
        ],
        "rows_with_more_than_one_failure": [
            {"row": row, "failures": n} for row, n in sorted(per_row.items()) if n > 1
        ][:MAX_LINES],
    }


def failed_rows(rule_id: str, results: list[Result]) -> dict:
    mine = [r for r in results if r.rule_id == rule_id]
    failed = [r for r in mine if r.result == FAILED]
    skipped = [r for r in mine if r.result == NOT_RUN]

    def line(r: Result) -> dict:
        details = {"row": r.row, "field": r.field, "value": r.value, "message": r.message}
        if r.line is not None:
            details["line_in_file"] = r.line
        if r.blocked_by:
            details["blocked_by"] = with_name(r.blocked_by)
        return details

    return {
        "rule": with_name(rule_id),
        "failed_count": len(failed),
        "not_run_count": len(skipped),
        "failed": [line(r) for r in failed[:MAX_LINES]],
        "not_run": [line(r) for r in skipped[:MAX_LINES]],
        "lists_are_cut_short": max(len(failed), len(skipped)) > MAX_LINES,
    }


def rule_definition(rule_id: str) -> dict:
    rule = RULES[rule_id]
    return {
        "rule_id": rule.id,
        "rule_name": rule.defect,
        "business_rule": rule.business_rule,
        "in_plain_english": DESCRIPTIONS[rule_id],
        "severity": rule.severity,
        "depends_on": [with_name(d) for d in rule.depends_on],
        "message": rule.message,
    }
