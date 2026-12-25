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


# A Summary point ends with the IDs of its rules in square brackets: IDs only, no names.
_IDS = "|".join(sorted(RULES, key=len, reverse=True))
ID_BRACKET = re.compile(rf"\[\s*(?:\b(?:{_IDS})\b\s*,?\s*)+\]")
ID_OR_BRACKET = re.compile(rf"(?P<bracket>{ID_BRACKET.pattern})|\b(?P<id>{_IDS})\b")


def add_rule_names(text: str) -> str:
    """Put the rule's name after any rule ID that was given without it. The IDs in square
    brackets stay as they are."""

    def named(match: re.Match) -> str:
        if match["bracket"]:
            return match[0]
        rule_id = match["id"]
        name = RULES[rule_id].defect
        after = text[match.end() :].lstrip(" \t(:-–—*").lower()
        before = text[: match.start()].rstrip(" \t(*").lower()
        if after.startswith(name.lower()) or before.endswith(name.lower()):
            return rule_id
        return f"{rule_id} {name}"

    return ID_OR_BRACKET.sub(named, text)


# ---- the format of a report (section 10 of the requirements)
OLD_HEADINGS = ("Top issues", "Patterns", "Verdict")  # reports saved before the Summary existed
ALL_HEADINGS = ("Top issues", "Patterns", "Summary", "Verdict")
SUMMARY_PARTS = ("Main root causes", "Overall impact", "Next steps")
MAX_POINTS = 3
MOCK_SUMMARY = "AI summary (mock): not written, no AI was used."
PART_LABELS = ("What:", "Possible root cause:", "Possible impact:", "Next:")
REQUIRED_TOOLS = ("get_top_issues", "get_patterns", "get_verdict")
SUMMARY_TOOL = "get_summary"  # code calls it when it writes the Summary
ISSUE_START = re.compile(r"^\d+\. ")


def tool_output(tool_calls: list[dict], name: str) -> dict | None:
    outputs = [c["output"] for c in tool_calls if c["tool"] == name and "output" in c]
    return outputs[-1] if outputs else None


def format_problems(report: str, tool_calls: list[dict]) -> list[str]:
    """What is wrong with the format of a report, in plain English. Empty if nothing is."""
    lines = [line.rstrip() for line in report.splitlines() if line.strip()]
    if lines and lines[0].startswith("MOCK REPORT."):
        lines = lines[1:]
    # An old report has no Summary heading: it is checked as before, with no warning about it.
    has_summary = "Summary" in (line.strip() for line in lines)
    HEADINGS = ALL_HEADINGS if has_summary else OLD_HEADINGS
    tools = (*REQUIRED_TOOLS, SUMMARY_TOOL) if has_summary else REQUIRED_TOOLS
    problems = [
        f"The report was not built from the {tool} tool."
        for tool in tools
        if tool_output(tool_calls, tool) is None
    ]

    where = {h: [i for i, line in enumerate(lines) if line.strip() == h] for h in HEADINGS}
    problems += [f"The heading '{h}' is missing." for h in HEADINGS if not where[h]]
    if all(where.values()):
        firsts = [where[h][0] for h in HEADINGS]
        if firsts != sorted(firsts):
            problems.append(f"The headings are not in the order {', '.join(HEADINGS)}.")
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
    if has_summary:
        problems += summary_problems(bodies["Summary"], tool_output(tool_calls, SUMMARY_TOOL))
    return problems


def summary_problems(body: list[str], checked: dict | None) -> list[str]:
    """What is wrong with the Summary: its three parts, its points, and the rules they name."""
    failed = {r["rule_id"] for r in (checked or {}).get("rules", []) if r["result"] == "Failed"}
    parts: dict[str, list[str]] = {}
    labels = [line[:-1] for line in body if line.endswith(":") and line[:-1] in SUMMARY_PARTS]
    if labels != list(SUMMARY_PARTS):
        return ["The Summary must have Main root causes, Overall impact and Next steps, in that order."]
    current = ""
    for line in body:
        if line.endswith(":") and line[:-1] in SUMMARY_PARTS:
            current = line[:-1]
            parts[current] = []
        else:
            parts[current].append(line)

    problems = []
    for part, lines in parts.items():
        points = [line[2:] for line in lines if line.startswith("- ")]
        if lines == ["None"]:
            if failed:
                problems.append(f"The Summary part '{part}' says None, but the checks found something.")
            continue
        if not failed:
            problems.append(f"The Summary part '{part}' has text, but the checks found nothing.")
            continue
        if not points or len(points) != len(lines):
            problems.append(f"The Summary part '{part}' must be a list of points starting with '- '.")
            continue
        if len(points) > MAX_POINTS:
            problems.append(f"The Summary part '{part}' has more than {MAX_POINTS} points.")
        for point in points:
            if point == MOCK_SUMMARY:
                continue
            if point == "(missing)":
                problems.append(f"The Summary part '{part}' is missing.")
                continue
            problems += point_problems(part, point, failed)
    return problems


def point_problems(part: str, point: str, failed: set[str]) -> list[str]:
    match = re.search(r"\[([^\[\]]*)\]\s*$", point)
    if not match:
        return [f"A point under '{part}' does not end with the rule IDs it is based on, in square brackets."]
    named = [x.strip() for x in match[1].split(",") if x.strip()]
    if not named:
        return [f"A point under '{part}' names no rule."]
    problems = []
    for rule_id in named:
        if rule_id not in RULES:
            problems.append(f"A point under '{part}' names {rule_id}, which is not a rule.")
        elif rule_id not in failed:
            problems.append(f"A point under '{part}' names {rule_id}, which did not fail.")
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
