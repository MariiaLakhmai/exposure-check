"""One function per rule. Each returns that rule's lines of the results table."""

from collections.abc import Callable
from dataclasses import dataclass, field

from .reader import CsvFile
from .results import FAILED, Result, make_result
from .rules import RULES


@dataclass
class FileUnderCheck:
    name: str
    csv: CsvFile
    results: list[Result] = field(default_factory=list)  # from the rules already run


CHECKS: dict[str, Callable[[FileUnderCheck], list[Result]]] = {}


def check(rule_id: str):
    def register(function):
        CHECKS[rule_id] = function
        return function

    return register


@check("FL01")
def file_can_be_read(target: FileUnderCheck) -> list[Result]:
    bad = target.csv.bad_lines
    if not bad:
        return [make_result(target.name, "FL01")]
    message = RULES["FL01"].message.format(file=target.name, n=len(bad), line=bad[0])
    return [
        make_result(target.name, "FL01", line=line, result=FAILED, message=message)
        for line in bad
    ]


@check("FL02")
def file_has_rows(target: FileUnderCheck) -> list[Result]:
    if target.csv.rows:
        return [make_result(target.name, "FL02")]
    message = RULES["FL02"].message.format(file=target.name)
    return [make_result(target.name, "FL02", result=FAILED, message=message)]
