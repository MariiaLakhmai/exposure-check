"""Builds the report (section 10 of the requirements).

Code writes the headings, the What lines, the fixed wording, the patterns and the verdict.
The AI writes only the "AI insight" sentences, which are put in after the fixed wording.
"""

import json
import re

from .tools import ToolBox

HEADINGS = ("Top issues", "Patterns", "Verdict")
PARTS = (
    ("Possible root cause", "possible_root_cause"),
    ("Possible impact", "possible_impact"),
    ("Next", "next"),
)
MOCK_BANNER = (
    "MOCK REPORT. The headings, What lines, fixed wording, patterns and verdict are written "
    "by code from the check results. No AI was used."
)
MOCK_INSIGHT = "AI insight (mock): not written, no AI was used."
MISSING_INSIGHT = "AI insight: (missing)"

ISSUE_LINE = re.compile(r"^\s*Issue\s+(\d+)\s*:?\s*$", re.IGNORECASE)
PART_LINE = re.compile(
    rf"^\s*({'|'.join(label for label, _ in PARTS)})\s*:\s*(.*)$", re.IGNORECASE
)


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


def assemble(toolbox: ToolBox, insights: dict[int, dict[str, str]] | None) -> str:
    """The whole report. Pass insights=None for a mock report."""
    issues = call(toolbox, "get_top_issues")
    patterns = call(toolbox, "get_patterns")
    verdict = call(toolbox, "get_verdict")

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

    lines += ["", HEADINGS[2], *verdict["lines"]]
    return "\n".join(lines)
