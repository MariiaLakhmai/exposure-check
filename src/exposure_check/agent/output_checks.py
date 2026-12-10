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
