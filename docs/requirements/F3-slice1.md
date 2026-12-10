# F3 slice 1: file and field checks on the Location file

Version: 0.1 (draft)

## 1. Goal
Give it one OED Location CSV. It says what is wrong, where, and what could not be checked.

## 2. Input
- One OED Location file (CSV).
- Field definitions and code lists come from the OED spec in ods-tools. Do not type them by hand.

## 3. Rules in this slice

10 file and field checks on an OED Location file.

| ID | Defect | Business rule | Severity | Depends on | Message |
|---|---|---|---|---|---|
| FL01 | File cannot be parsed | IF the file cannot be read (encoding, delimiter, broken quoting, ragged rows) THEN stop processing that file and report the failing lines. | Blocking | — | Cannot read {file}: {n} malformed rows (first at line {line}). |
| FL02 | Empty file | IF the file has a header but no rows THEN report and skip. | Blocking | FL01 | {file} contains no rows. |
| FL04 | Duplicate column | IF two columns map to the same OED field THEN stop: values cannot be attributed. | Blocking | FL01 | {file} has two columns for {field}. |
| FL05 | Non-OED column | IF a column name is not an OED field THEN report it. IF it resembles an OED field (synonym list) THEN report as possible lossy mapping. | Warning | FL01 | Column '{col}' is not an OED field and was ignored{; it may be intended as {field}}. |
| SF01 | Required column missing | IF column for a required field is absent from the file THEN fail the file for that field. No row-level checks run on it. | Blocking | FL01, FL04 | Required column {field} is missing from {file}. Checks that depend on it were not run. |
| SF02 | Required value blank | IF value is blank, null or whitespace in a required field THEN flag the row. Exclude the row from every calculation that needs the field. | Error | SF01 | {n} rows in {file} have no {field} (required). These rows are excluded from {affected outputs}. |
| SF04 | Wrong data type | IF value cannot be parsed as the declared type (text, currency symbols, thousands separators, decimals in an integer field) THEN flag. Never coerce silently. | Error | — | {n} values in {field} are not valid {type} (e.g. '{example}'). |
| SF05 | Outside OED valid range | IF numeric value is below min or above max of the OED valid range THEN flag. | Error | SF04 | {n} values in {field} fall outside the OED range {range}. |
| SF07a | Invalid code (core lists) | IF value is not in the OED code list (for AreaCode: not valid for the row's CountryCode) THEN flag. Peril lists are split on ';' and each code checked. | Error | — | {n} rows use {field} codes not in OED {version}: {values}. |
| SF08 | Invalid date | IF value is not YYYY-MM-DD or is not a real calendar date THEN flag. | Error | — | {n} values in {field} are not valid YYYY-MM-DD dates. |

"Depends on": if that rule fails, this one is not run on those rows.

### Limits in this version
- SF07a: checks CountryCode, OccupancyCode and ConstructionCode only. AreaCode and peril fields come later.
- FL05: no synonym list yet, so the message ends at 'was ignored.'
- SF02: {affected outputs} reads 'calculations that need {field}'.

## 4. Rules of behaviour
- Never fill in, guess or silently convert a value.
- A rule runs after the rules it depends on. Every rule reports one result: Passed, Failed, Not run (with the blocking rule), Not applicable or Not assessed.
- Same file in, same result out.
- No AI in this slice.

## 5. Output
- A summary in the Terminal: rule ID, result, severity, message, number of rows.
- A CSV report with one line per finding, including row numbers.

## 6. Out of scope
Not in this version:
- Other OED files: Account, ReinsInfo and ReinsScope. Only the Location file is checked.
- Code checks for AreaCode and peril fields. Only CountryCode, OccupancyCode and ConstructionCode are checked.

## 7. Done when
- The clean test file produces no failures.
- Every planted error is reported with the right rule ID, count and row numbers.
- All tests pass.

## 8. Decisions

### Which rules run
- If FL02 fails (no rows), all later rules are Not run, including FL04, FL05 and SF01.
- If FL04 fails (duplicate column), all later rules are Not run, including FL05.
- If a value fails SF04, SF05 is Not run for that value only. Other numeric values in the same row are still range-checked.
- An invalid date is reported by SF08 only, not by SF04 as well.
- If a required column is missing, SF02 is Not run for that field and still runs on the other required fields.

### Reporting
- Row numbers are data rows: row 1 is the first row under the header. FL01 is the exception and reports line numbers in the file (the header is line 1).
- The CSV report gives results per rule and field.
- The Terminal summary gives one result per rule: Failed if any field failed, otherwise Not run if any was skipped, otherwise Passed.
