"""One function per rule. Each returns that rule's lines of the results table."""

from collections.abc import Callable
from dataclasses import dataclass, field

from . import spec
from .reader import CsvFile
from .results import FAILED, PASSED, Result, make_result
from .rules import RULES


@dataclass
class FileUnderCheck:
    name: str
    csv: CsvFile
    results: list[Result] = field(default_factory=list)  # from the rules already run

    @property
    def columns(self) -> dict[str, int]:
        """OED field name -> position of its column in the file."""
        names = (spec.field_name(c) for c in self.csv.header)
        return {name: i for i, name in enumerate(names) if name}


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


@check("FL04")
def no_duplicate_columns(target: FileUnderCheck) -> list[Result]:
    columns_by_field: dict[str, list[str]] = {}
    for column in target.csv.header:
        if name := spec.field_name(column):
            columns_by_field.setdefault(name.lower(), []).append(name)
    duplicates = [names[0] for names in columns_by_field.values() if len(names) > 1]
    if not duplicates:
        return [make_result(target.name, "FL04")]
    return [
        make_result(
            target.name,
            "FL04",
            field=name,
            result=FAILED,
            message=RULES["FL04"].message.format(file=target.name, field=name),
        )
        for name in duplicates
    ]


@check("FL05")
def only_oed_columns(target: FileUnderCheck) -> list[Result]:
    unknown = [c for c in target.csv.header if spec.field_name(c) is None]
    if not unknown:
        return [make_result(target.name, "FL05")]
    return [
        make_result(
            target.name,
            "FL05",
            field=column,
            result=FAILED,
            message=RULES["FL05"].message.format(col=column),
        )
        for column in unknown
    ]


@check("SF01")
def required_columns_present(target: FileUnderCheck) -> list[Result]:
    results = []
    for name in spec.REQUIRED_FIELDS:
        present = name in target.columns
        message = "" if present else RULES["SF01"].message.format(file=target.name, field=name)
        results.append(
            make_result(
                target.name,
                "SF01",
                field=name,
                result=PASSED if present else FAILED,
                message=message,
            )
        )
    return results
