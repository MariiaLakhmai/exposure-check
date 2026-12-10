"""Read a CSV file exactly as written. No value is converted, filled in or renamed."""

import csv
import io
from dataclasses import dataclass, field

OTHER_DELIMITERS = (";", "\t", "|")


@dataclass
class CsvFile:
    header: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    bad_lines: list[int] = field(default_factory=list)  # line 1 is the header


def read_csv(data: bytes) -> CsvFile:
    """Return the header and rows, or the line numbers that cannot be read.

    Only UTF-8 is accepted, with or without a byte order mark.
    """
    # UTF-16 and UTF-32 are full of zero bytes, which a UTF-8 CSV never contains.
    # Without this check some of them would decode as UTF-8 and be read as nonsense.
    if b"\x00" in data:
        return CsvFile(bad_lines=[1])

    undecodable = []
    for number, line in enumerate(data.split(b"\n"), start=1):
        try:
            line.decode("utf-8")
        except UnicodeDecodeError:
            undecodable.append(number)
    if undecodable:
        return CsvFile(bad_lines=undecodable)

    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    records = []  # (line the record starts on, values)
    bad_lines = []
    while True:
        start = reader.line_num + 1
        try:
            values = next(reader)
        except StopIteration:
            break
        except csv.Error:
            # Broken quoting: nothing after this point can be read reliably.
            bad_lines.append(start)
            break
        records.append((start, values))

    # Empty lines at the very end of a file are harmless.
    while records and not records[-1][1]:
        records.pop()

    if not records:
        return CsvFile(bad_lines=bad_lines or [1])

    header = records[0][1]
    if len(header) == 1 and any(d in header[0] for d in OTHER_DELIMITERS):
        return CsvFile(bad_lines=[1])

    bad_lines += [line for line, values in records[1:] if len(values) != len(header)]
    if bad_lines:
        return CsvFile(bad_lines=sorted(bad_lines))

    return CsvFile(header=header, rows=[values for _, values in records[1:]])
