"""Code checks on what the agent writes. They use no AI."""

import json
import re

from ..rules import RULES

# Longest first, so that SF07a is not read as a shorter ID.
RULE_ID = re.compile(rf"\b({'|'.join(sorted(RULES, key=len, reverse=True))})\b")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
LIST_MARKER = re.compile(r"^\s*\d+[.)]\s", re.MULTILINE)  # "1. " at the start of a line


def numbers_in(text: str) -> list[str]:
    """The numbers written in digits, as written. Rule IDs and list numbering don't count."""
    return NUMBER.findall(LIST_MARKER.sub(" ", RULE_ID.sub(" ", text)))


def unverified_numbers(answer: str, tool_calls: list[dict], question: str = "") -> list[str]:
    """Numbers in the answer that appear in no tool result, nor in the question."""
    outputs = [json.dumps(c["output"], ensure_ascii=False) for c in tool_calls if "output" in c]
    known = set(NUMBER.findall(" ".join([*outputs, question])))
    return list(dict.fromkeys(n for n in numbers_in(answer) if n not in known))


def add_rule_names(text: str) -> str:
    """Put the rule's name after any rule ID that was given without it."""

    def named(match: re.Match) -> str:
        rule_id = match[1]
        name = RULES[rule_id].defect
        after = text[match.end() :].lstrip(" \t(:-–—*").lower()
        before = text[: match.start()].rstrip(" \t(*").lower()
        if after.startswith(name.lower()) or before.endswith(name.lower()):
            return rule_id
        return f"{rule_id} {name}"

    return RULE_ID.sub(named, text)


# ---- the format of a report (section 10 of the requirements)
HEADINGS = ("Top issues", "Patterns", "Verdict")
PART_LABELS = ("What:", "Possible root cause:", "Possible impact:", "Next:")
REQUIRED_TOOLS = ("get_top_issues", "get_patterns", "get_verdict")
ISSUE_START = re.compile(r"^\d+\. ")


def tool_output(tool_calls: list[dict], name: str) -> dict | None:
    outputs = [c["output"] for c in tool_calls if c["tool"] == name and "output" in c]
    return outputs[-1] if outputs else None


def format_problems(report: str, tool_calls: list[dict]) -> list[str]:
    """What is wrong with the format of a report, in plain English. Empty if nothing is."""
    problems = [
        f"The report was not built from the {tool} tool."
        for tool in REQUIRED_TOOLS
        if tool_output(tool_calls, tool) is None
    ]
    lines = [line.rstrip() for line in report.splitlines() if line.strip()]
    if lines and lines[0].startswith("MOCK REPORT."):
        lines = lines[1:]

    where = {h: [i for i, line in enumerate(lines) if line.strip() == h] for h in HEADINGS}
    problems += [f"The heading '{h}' is missing." for h in HEADINGS if not where[h]]
    if all(where.values()):
        firsts = [where[h][0] for h in HEADINGS]
        if firsts != sorted(firsts):
            problems.append("The headings are not in the order Top issues, Patterns, Verdict.")
        if firsts[0] != 0:
            problems.append("There is text before the heading 'Top issues'.")
    else:
        return problems

    bounds = [where[h][0] for h in HEADINGS] + [len(lines)]
    bodies = {h: lines[bounds[i] + 1 : bounds[i + 1]] for i, h in enumerate(HEADINGS)}
    for heading in HEADINGS:
        if not bodies[heading]:
            problems.append(f"The part '{heading}' is empty.")

    issues = tool_output(tool_calls, "get_top_issues")
    found = tool_output(tool_calls, "get_patterns")
    for heading, has_content in (
        ("Top issues", bool(issues and issues["issues"])),
        ("Patterns", bool(found and found["patterns"])),
    ):
        body = bodies[heading]
        if body and has_content and body == ["None"]:
            problems.append(f"The part '{heading}' says None, but the checks found something.")
        if body and not has_content and body != ["None"] and issues is not None:
            problems.append(f"The part '{heading}' has text, but the checks found nothing.")

    problems += issue_problems(bodies["Top issues"], issues)
    return problems


def issue_problems(body: list[str], issues: dict | None) -> list[str]:
    blocks: list[list[str]] = []
    for line in body:
        if ISSUE_START.match(line):
            blocks.append([line])
        elif blocks and line.startswith(" "):
            blocks[-1].append(line.strip())
    problems = []
    if issues is not None and len(blocks) != len(issues["issues"]):
        problems.append("The number of top issues is not the number the checks found.")
    for number, block in enumerate(blocks, start=1):
        parts = [line for line in block[1:] if line.startswith(PART_LABELS)]
        if [p.split(":")[0] + ":" for p in parts] != list(PART_LABELS):
            problems.append(
                f"Issue {number} must have What, Possible root cause, Possible impact and Next, in that order."
            )
            continue
        for part in parts[1:]:
            label = part.split(":")[0]
            if "AI insight" not in part or "AI insight: (missing)" in part:
                problems.append(f"Issue {number} has no AI insight under '{label}'.")
    return problems
