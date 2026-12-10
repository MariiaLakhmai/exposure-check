"""Run the rules in order on one file and return the results table."""

from .checks import CHECKS, FileUnderCheck
from .reader import read_csv
from .results import FAILED, Result, count_skipped_values, not_run
from .rules import RULES, STOPS_THE_FILE


def run_checks(file_name: str, data: bytes) -> list[Result]:
    target = FileUnderCheck(file_name, read_csv(data))
    stopped_by = None
    for rule_id in RULES:
        if rule_id not in CHECKS:
            continue
        if stopped_by:
            target.results.append(not_run(file_name, rule_id, stopped_by))
            continue
        found = count_skipped_values(CHECKS[rule_id](target))
        target.results.extend(found)
        if rule_id in STOPS_THE_FILE and any(r.result == FAILED for r in found):
            stopped_by = rule_id
    return target.results
