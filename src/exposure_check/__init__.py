import argparse
from pathlib import Path

from .engine import run_checks
from .results import summarise


def main(argv: list[str] | None = None) -> None:
    """Check one OED Location file and print one line per rule."""
    parser = argparse.ArgumentParser(prog="exposure-check", description=main.__doc__)
    parser.add_argument("file", type=Path, help="an OED Location CSV file")
    path = parser.parse_args(argv).file

    summaries = summarise(run_checks(path.name, path.read_bytes()))

    print(f"{'Rule':<6} {'Result':<15} {'Severity':<9} {'Failed':>6} {'Not run':>8}")
    for s in summaries:
        print(
            f"{s.rule_id:<6} {s.result:<15} {s.severity:<9} "
            f"{s.counts['Failed']:>6} {s.counts['Not run']:>8}"
        )
        for message in s.messages:
            print(f"         {message}")
