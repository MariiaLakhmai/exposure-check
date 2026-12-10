"""One function per rule. Each returns that rule's lines of the results table."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from . import spec
from .reader import CsvFile
from .results import (
    FAILED,
    NOT_APPLICABLE,
    PASSED,
    Result,
    make_result,
    not_run,
)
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

    def values(self, name: str) -> list[tuple[int, str]]:
        """(data row number, exact text) for every value of a field."""
        position = self.columns[name]
        return [(number, row[position]) for number, row in enumerate(self.csv.rows, start=1)]


CHECKS: dict[str, Callable[[FileUnderCheck], list[Result]]] = {}


def is_blank(name: str, value: str) -> bool:
    """Empty or only spaces. In a required field the text NULL also counts as blank."""
    text = value.strip()
    return not text or (name in spec.REQUIRED_FIELDS and text.upper() == "NULL")


def field_results(
    target: FileUnderCheck,
    rule_id: str,
    name: str,
    judged: list[tuple[int, str, str]],
    **message_parts,
) -> list[Result]:
    """Turn (row, value, result) into results table lines, filling in the rule's message."""
    failed = [value for _, value, result in judged if result == FAILED]
    message = ""
    if failed:
        parts = {key: make(failed) for key, make in message_parts.items()}
        message = RULES[rule_id].message.format(
            file=target.name, field=name, n=len(failed), **parts
        )
    return [
        make_result(
            target.name,
            rule_id,
            field=name,
            row=row,
            value=value,
            result=result,
            message=message if result == FAILED else "",
        )
        for row, value, result in judged
    ]


def nothing_to_check(target: FileUnderCheck, rule_id: str) -> list[Result]:
    return [make_result(target.name, rule_id, result=NOT_APPLICABLE)]


NUMBER_PATTERNS = {
    "whole number": re.compile(r"[+-]?[0-9]+"),
    "number": re.compile(r"[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?"),
}


def is_real_date(value: str) -> bool:
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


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


@check("SF02")
def required_values_present(target: FileUnderCheck) -> list[Result]:
    results = []
    for name in spec.REQUIRED_FIELDS:
        if name not in target.columns:
            results += [
                not_run(target.name, "SF02", "SF01", field=name, row=number)
                for number in range(1, len(target.csv.rows) + 1)
            ]
            continue
        judged = [
            (row, value, FAILED if is_blank(name, value) else PASSED)
            for row, value in target.values(name)
        ]
        results += field_results(target, "SF02", name, judged)
    return results


@check("SF04")
def values_have_the_right_type(target: FileUnderCheck) -> list[Result]:
    results = []
    for name in target.columns:
        kind = spec.data_type(name)
        if kind not in NUMBER_PATTERNS:
            continue  # text has no type to fail; dates are SF08's job
        judged = []
        for row, value in target.values(name):
            if is_blank(name, value):
                judged.append((row, value, NOT_APPLICABLE))
            else:
                valid = NUMBER_PATTERNS[kind].fullmatch(value)
                judged.append((row, value, PASSED if valid else FAILED))
        results += field_results(
            target, "SF04", name, judged, type=lambda _, k=kind: k, example=lambda f: f[0]
        )
    return results or nothing_to_check(target, "SF04")


@check("SF05")
def numbers_are_in_range(target: FileUnderCheck) -> list[Result]:
    wrong_type = {
        (r.field, r.row) for r in target.results if r.rule_id == "SF04" and r.result == FAILED
    }
    results = []
    for name in target.columns:
        ranges = spec.valid_range(name)
        if ranges is None or spec.data_type(name) not in NUMBER_PATTERNS:
            continue
        judged, blocked = [], []
        for row, value in target.values(name):
            if (name, row) in wrong_type:
                blocked.append(
                    not_run(target.name, "SF05", "SF04", field=name, row=row, value=value)
                )
            elif is_blank(name, value):
                judged.append((row, value, NOT_APPLICABLE))
            else:
                valid = spec.is_in_range(float(value), ranges)
                judged.append((row, value, PASSED if valid else FAILED))
        found = field_results(
            target, "SF05", name, judged, range=lambda _, r=ranges: spec.describe_range(r)
        )
        results += sorted(found + blocked, key=lambda r: r.row)
    return results or nothing_to_check(target, "SF05")


@check("SF07a")
def codes_are_in_the_oed_lists(target: FileUnderCheck) -> list[Result]:
    results = []
    for name, codes in spec.CODE_LISTS.items():
        if name not in target.columns:
            if name in spec.REQUIRED_FIELDS:
                results += [
                    not_run(target.name, "SF07a", "SF01", field=name, row=number)
                    for number in range(1, len(target.csv.rows) + 1)
                ]
            continue
        judged = []
        for row, value in target.values(name):
            if is_blank(name, value):
                judged.append((row, value, NOT_APPLICABLE))
            else:
                judged.append((row, value, PASSED if value in codes else FAILED))
        results += field_results(
            target,
            "SF07a",
            name,
            judged,
            version=lambda _: spec.VERSION,
            values=lambda failed: ", ".join(dict.fromkeys(failed)),
        )
    return results or nothing_to_check(target, "SF07a")


@check("SF08")
def dates_are_valid(target: FileUnderCheck) -> list[Result]:
    results = []
    for name in target.columns:
        if spec.data_type(name) != "date":
            continue
        judged = []
        for row, value in target.values(name):
            if is_blank(name, value):
                judged.append((row, value, NOT_APPLICABLE))
            else:
                judged.append((row, value, PASSED if is_real_date(value) else FAILED))
        results += field_results(target, "SF08", name, judged)
    return results or nothing_to_check(target, "SF08")
