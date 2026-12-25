"""Builds the report (section 10 of the requirements).

Code writes the headings, the What lines, the fixed wording, the patterns and the verdict.
The AI writes only the "AI insight" sentences, which are put in after the fixed wording, and
the three parts of the Summary of the whole file. Code checks the Summary (output_checks.py).
"""

import json
import re

from .tools import ToolBox

HEADINGS = ("Top issues", "Patterns", "Summary", "Verdict")
PARTS = (
    ("Possible root cause", "possible_root_cause"),
    ("Possible impact", "possible_impact"),
    ("Next", "next"),
)
SUMMARY_PARTS = ("Main root causes", "Overall impact", "Next steps")
MAX_POINTS = 3
MOCK_BANNER = (
    "MOCK REPORT. The headings, What lines, fixed wording, patterns and verdict are written "
    "by code from the check results. No AI was used."
)
MOCK_SUMMARY = "AI summary (mock): not written, no AI was used."
MISSING_SUMMARY = "(missing)"
MOCK_INSIGHT = "AI insight (mock): not written, no AI was used."
MISSING_INSIGHT = "AI insight: (missing)"

SUMMARY_LINE = re.compile(r"^\s*Summary\s*:?\s*$", re.IGNORECASE)
SUMMARY_PART_LINE = re.compile(
    rf"^\s*({'|'.join(SUMMARY_PARTS)})\s*:?\s*(.*)$", re.IGNORECASE
)
BULLET = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])\s+(.*)$")
ISSUE_LINE = re.compile(r"^\s*Issue\s+(\d+)\s*:?\s*$", re.IGNORECASE)
PART_LINE = re.compile(
    rf"^\s*({'|'.join(label for label, _ in PARTS)})\s*:\s*(.*)$", re.IGNORECASE
)


def split_reply(text: str) -> tuple[str, str]:
    """The AI's reply as (insights, summary): everything before the line "Summary", and after."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if SUMMARY_LINE.match(line):
            return "\n".join(lines[:i]), "\n".join(lines[i + 1 :])
    return text, ""


def parse_summary(text: str) -> dict[str, list[str]]:
    """The AI's summary points by part, from lines such as "Overall impact:" and "- A point.
    [SF04]". A point may wrap onto the next line. Anything else in the reply is ignored."""
    parts: dict[str, list[str]] = {}
    part = None
    for line in text.splitlines():
        if match := SUMMARY_PART_LINE.match(line):
            part = next(n for n in SUMMARY_PARTS if n.lower() == match[1].lower())
            parts.setdefault(part, [])
            if match[2].strip():  # a point written on the heading line
                parts[part].append(match[2].strip().removeprefix("- "))
        elif part and (match := BULLET.match(line)):
            parts[part].append(match[1].strip())
        elif part and parts[part] and line.strip():
            parts[part][-1] += " " + line.strip()
    return parts


def summary_lines(summary: dict[str, list[str]] | None, anything_failed: bool) -> list[str]:
    """The Summary part of the report. summary=None is a mock report."""
    lines = [HEADINGS[2]]
    for part in SUMMARY_PARTS:
        lines.append(f"{part}:")
        if not anything_failed:
            lines.append("None")
        elif summary is None:
            lines.append(f"- {MOCK_SUMMARY}")
        else:
            points = [" ".join(p.split()) for p in summary.get(part, []) if p.strip()]
            lines += [f"- {p}" for p in points] or [f"- {MISSING_SUMMARY}"]
    return lines


def parse_insights(text: str) -> dict[int, dict[str, str]]:
    """The AI's insights by issue number and part name, from lines such as
    "Issue 1" and "Possible impact: ...". Anything else in the reply is ignored."""
    insights: dict[int, dict[str, str]] = {}
    issue = label = None
    for line in text.splitlines():
        if match := ISSUE_LINE.match(line):
            issue, label = int(match[1]), None
            insights.setdefault(issue, {})
        elif issue is not None and (match := PART_LINE.match(line)):
            label = next(name for name, _ in PARTS if name.lower() == match[1].lower())
            insights[issue][label] = match[2].strip()
        elif issue is not None and label and line.strip():
            insights[issue][label] += " " + line.strip()  # a reply that wraps a long line
    return insights


def insight_line(insights: dict[int, dict[str, str]] | None, rank: int, label: str) -> str:
    if insights is None:
        return MOCK_INSIGHT
    text = " ".join(insights.get(rank, {}).get(label, "").split())
    if not text:
        return MISSING_INSIGHT
    if text.rstrip(".").lower() == "none":
        return "AI insight: None."
    return f"AI insight: {text}"


def call(toolbox: ToolBox, name: str) -> dict:
    return json.loads(toolbox.call(name, {}))


def assemble(
    toolbox: ToolBox,
    insights: dict[int, dict[str, str]] | None,
    summary: dict[str, list[str]] | None = None,
) -> str:
    """The whole report. Pass insights=None for a mock report."""
    issues = call(toolbox, "get_top_issues")
    patterns = call(toolbox, "get_patterns")
    verdict = call(toolbox, "get_verdict")
    anything_failed = call(toolbox, "get_summary")["totals"]["rules_failed"] > 0

    lines = [MOCK_BANNER, ""] if insights is None else []
    lines.append(HEADINGS[0])
    for issue in issues["issues"]:
        lines.append(f"{issue['rank']}. {issue['rule']} ({issue['severity']})")
        lines.append(f"   What: {issue['what']}")
        for label, key in PARTS:
            lines.append(
                f"   {label}: {issue[key]} {insight_line(insights, issue['rank'], label)}"
            )
    if issues["not_shown"]:
        lines.append(f"Not shown: {', '.join(issues['not_shown'])}.")
    if not issues["issues"]:
        lines.append("None")

    lines += ["", HEADINGS[1]]
    lines += [f"- {p['text']}" for p in patterns["patterns"]] or ["None"]
    if patterns["not_listed"]:
        lines.append(f"- And {patterns['not_listed']} more.")

    lines += ["", *summary_lines(summary, anything_failed)]
    lines += ["", HEADINGS[3], *verdict["lines"]]
    return "\n".join(lines)
