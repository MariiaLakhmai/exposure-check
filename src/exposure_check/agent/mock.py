"""Mock mode: pre-written sentences filled in from the tools. No AI is called."""

import json

from .output_checks import RULE_ID
from .prompts import CANNOT_BE_DETERMINED
from .reply import Reply
from .tools import ToolBox, with_name

MODEL = "mock"  # the name a mock reply gives as its model


def reply(toolbox: ToolBox, question: str) -> Reply:
    """A mock answer to a question. The mock report is built in report.py."""
    return Reply(answer(toolbox, question), MODEL)


def call(toolbox: ToolBox, name: str, **arguments) -> dict:
    return json.loads(toolbox.call(name, arguments))


def listed(values) -> str:
    return ", ".join(str(v) for v in values)


def answer(toolbox: ToolBox, question: str) -> str:
    """Answers questions that name a rule, or ask about fields. Nothing else."""
    if match := RULE_ID.search(question):
        return about_rule(toolbox, match[1])
    if "field" in question.lower():
        return about_fields(toolbox)
    return f"MOCK ANSWER. {CANNOT_BE_DETERMINED}"


def about_rule(toolbox: ToolBox, rule_id: str) -> str:
    output = call(toolbox, "get_failed_rows", rule_id=rule_id)
    definition = call(toolbox, "get_rule_definition", rule_id=rule_id)
    counts = f"failed {output['failed_count']}, not run {output['not_run_count']}."
    lines = [f"MOCK ANSWER. {with_name(rule_id)}: {counts}"]
    if rows := sorted({x["row"] for x in output["failed"] if x["row"] is not None}):
        lines.append(f"Failed in rows: {listed(rows)}.")
    lines += list(dict.fromkeys(x["message"] for x in output["failed"]))
    if rows := sorted({x["row"] for x in output["not_run"] if x["row"] is not None}):
        lines.append(f"Not run in rows: {listed(rows)}.")
    lines += list(dict.fromkeys(x["message"] for x in output["not_run"]))
    lines.append(f"Why: {definition['business_rule']}")
    return "\n".join(lines)


def about_fields(toolbox: ToolBox) -> str:
    fields = call(toolbox, "get_failures_by_field")["fields"]
    if not fields:
        return "MOCK ANSWER. No field has failures."
    worst = [f for f in fields if f["failures"] == fields[0]["failures"]]
    return "\n".join(
        ["MOCK ANSWER. Most failures:"]
        + [
            f"- {f['field']}: {f['failures']}, rows {listed(f['rows'])} "
            f"({listed(f['rules'])})."
            for f in worst
        ]
    )
