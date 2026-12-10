# Answer key

Every error deliberately planted in the synthetic test files. Field definitions and codes are from OED 5.0.0, as shipped with ods-tools.

**Row** is the data row: row 1 is the first row under the header. **Line** is the line in the file as a text editor shows it (the header is line 1). Reports use the data row; only FL01 reports line numbers.

## loc_clean.csv

20 rows. No planted errors. No rule should fail.

## loc_row_errors.csv

20 rows. One planted error per row in rows 2–18. Rows 1, 19 and 20 are clean.

| File | Row | Line | Field | Rule | Planted value | What is wrong |
|---|---|---|---|---|---|---|
| loc_row_errors.csv | 2 | 3 | LocNumber | SF02 | (empty) | blank |
| loc_row_errors.csv | 3 | 4 | LocCurrency | SF02 | (empty) | blank |
| loc_row_errors.csv | 4 | 5 | LocPerilsCovered | SF02 | (3 spaces) | whitespace only |
| loc_row_errors.csv | 5 | 6 | BuildingTIV | SF04 | `£260000` | currency symbol |
| loc_row_errors.csv | 6 | 7 | ContentsTIV | SF04 | `60,000` | thousands separator |
| loc_row_errors.csv | 7 | 8 | YearBuilt | SF04 | `1978.5` | decimal in a whole-number field |
| loc_row_errors.csv | 8 | 9 | OtherTIV | SF04 | `unknown` | text in a number field |
| loc_row_errors.csv | 9 | 10 | Latitude | SF05 | `95.2000` | above max 90 |
| loc_row_errors.csv | 10 | 11 | Longitude | SF05 | `-200.0000` | below min -180 |
| loc_row_errors.csv | 11 | 12 | BuildingTIV | SF05 | `-5000` | below min 0 |
| loc_row_errors.csv | 12 | 13 | NumberOfStoreys | SF05 | `-5` | below min -3 |
| loc_row_errors.csv | 13 | 14 | CountryCode | SF07a | `ZZ` | not a country code |
| loc_row_errors.csv | 14 | 15 | OccupancyCode | SF07a | `9999` | not an occupancy code |
| loc_row_errors.csv | 15 | 16 | ConstructionCode | SF07a | `4321` | not a construction code |
| loc_row_errors.csv | 16 | 17 | LocInceptionDate | SF08 | `01/01/2026` | wrong format |
| loc_row_errors.csv | 17 | 18 | LocExpiryDate | SF08 | `2026-02-30` | date does not exist |
| loc_row_errors.csv | 18 | 19 | LocInceptionDate | SF08 | `2026-13-01` | month 13 does not exist |
| loc_row_errors.csv | — (column) | 1 | BrokerNotes | FL05 | extra column | not an OED field |

Expected counts:

| Rule | Findings | Rows |
|---|---|---|
| SF02 | 3 | 2, 3, 4 |
| SF04 | 4 | 5, 6, 7, 8 |
| SF05 | 4 | 9, 10, 11, 12 |
| SF07a | 3 | 13, 14, 15 |
| SF08 | 3 | 16, 17, 18 |
| FL05 | 1 | (column, not a row) |

FL01, FL02, FL04 and SF01 should pass on this file.

## loc_null_and_na.csv

3 rows. The text NULL counts as blank. NA is the country code for Namibia, so row 3 is clean.

| File | Row | Line | Field | Rule | Planted value | What is wrong |
|---|---|---|---|---|---|---|
| loc_null_and_na.csv | 1 | 2 | LocCurrency | SF02 | `NULL` | NULL counts as blank |
| loc_null_and_na.csv | 2 | 3 | LocNumber | SF02 | `null` | NULL counts as blank, in any capitals |

## loc_blank_optional.csv

3 rows. One optional value is blank in each. A blank optional value is not an error: the checks on it show Not applicable.

| File | Row | Field | Not applicable for |
|---|---|---|---|
| loc_blank_optional.csv | 1 | BuildingTIV | SF04, SF05 |
| loc_blank_optional.csv | 2 | OccupancyCode | SF04, SF07a |
| loc_blank_optional.csv | 3 | LocExpiryDate | SF08 |

## Small files (file-level errors)

| File | Row | Line | Field | Rule | What is wrong | Expected behaviour |
|---|---|---|---|---|---|---|
| loc_fl01_ragged_rows.csv | 2 | 3 | — (whole row) | FL01 | 19 values, header has 18 | Stop. 2 malformed rows, first at line 3 |
| loc_fl01_ragged_rows.csv | 4 | 5 | — (whole row) | FL01 | 17 values, header has 18 | (counted above) |
| loc_fl01_bad_encoding.csv | 2 | 3 | — (whole row) | FL01 | not UTF-8 text (a Latin-1 pound sign) | Stop. 1 malformed row, line 3 |
| loc_fl01_semicolon.csv | — | 1 | — (whole file) | FL01 | separated by semicolons, not commas | Stop. 1 malformed row, line 1 |
| loc_fl01_broken_quoting.csv | 2 | 3 | — (whole row) | FL01 | text after a closing quote | Stop. 1 malformed row, line 3 |
| loc_fl02_header_only.csv | — | 1 | — | FL02 | header, no rows | Report and skip the file |
| loc_fl04_duplicate_column.csv | — | 1 | BuildingTIV | FL04 | columns `BuildingTIV` and `buildingtiv` | Stop |
| loc_fl04_exact_duplicate_column.csv | — | 1 | BuildingTIV | FL04 | two columns both named `BuildingTIV` | Stop |
| loc_sf01_missing_column.csv | — | 1 | LocCurrency | SF01 | required column absent | Fail the file for LocCurrency; checks that depend on it are not run |
| loc_sf01_missing_countrycode.csv | — | 1 | CountryCode | SF01 | required column absent | Fail the file for CountryCode; SF02 and SF07a are not run for it |
| loc_blank_line_between_rows.csv | — | 3 | — (whole row) | FL01 | empty line between data rows | Stop. 1 malformed row, line 3 |
| loc_fl01_utf16.csv | — | 1 | — (whole file) | FL01 | saved as UTF-16, not UTF-8 | Stop. 1 malformed row, line 1 |
| loc_fl01_utf16_no_bom.csv | — | 1 | — (whole file) | FL01 | saved as UTF-16 without a byte order mark | Stop. 1 malformed row, line 1 |

## Files that must be accepted

| File | What is unusual | Expected behaviour |
|---|---|---|
| loc_blank_lines_at_end.csv | two empty lines after the last row | Ignored. 3 rows, no rule fails |
| loc_utf8_bom.csv | UTF-8 with a byte order mark, as Excel saves it | Read normally. 3 rows, no rule fails |

## Expected result of every rule, by file

### loc_clean.csv

| Rule | Expected result |
|---|---|
| FL01 | Passed |
| FL02 | Passed |
| FL04 | Passed |
| FL05 | Passed |
| SF01 | Passed |
| SF02 | Passed |
| SF04 | Passed |
| SF05 | Passed |
| SF07a | Passed |
| SF08 | Passed |

### loc_row_errors.csv

| Rule | Expected result |
|---|---|
| FL01 | Passed |
| FL02 | Passed |
| FL04 | Passed |
| FL05 | Failed: column BrokerNotes |
| SF01 | Passed |
| SF02 | Failed: rows 2, 3, 4 |
| SF04 | Failed: rows 5, 6, 7, 8 |
| SF05 | Failed: rows 9, 10, 11, 12. Not run (SF04) on rows 5, 6, 7, 8 |
| SF07a | Failed: rows 13, 14, 15 |
| SF08 | Failed: rows 16, 17, 18 |

### loc_fl01_ragged_rows.csv

| Rule | Expected result |
|---|---|
| FL01 | Failed: 2 malformed rows, lines 3 and 5 |
| FL02 | Not run (FL01) |
| FL04 | Not run (FL01) |
| FL05 | Not run (FL01) |
| SF01 | Not run (FL01) |
| SF02 | Not run (FL01) |
| SF04 | Not run (FL01) |
| SF05 | Not run (FL01) |
| SF07a | Not run (FL01) |
| SF08 | Not run (FL01) |

### loc_fl02_header_only.csv

| Rule | Expected result |
|---|---|
| FL01 | Passed |
| FL02 | Failed |
| FL04 | Not run (FL02) |
| FL05 | Not run (FL02) |
| SF01 | Not run (FL02) |
| SF02 | Not run (FL02) |
| SF04 | Not run (FL02) |
| SF05 | Not run (FL02) |
| SF07a | Not run (FL02) |
| SF08 | Not run (FL02) |

### loc_fl04_duplicate_column.csv

| Rule | Expected result |
|---|---|
| FL01 | Passed |
| FL02 | Passed |
| FL04 | Failed: BuildingTIV |
| FL05 | Not run (FL04) |
| SF01 | Not run (FL04) |
| SF02 | Not run (FL04) |
| SF04 | Not run (FL04) |
| SF05 | Not run (FL04) |
| SF07a | Not run (FL04) |
| SF08 | Not run (FL04) |

### loc_fl04_exact_duplicate_column.csv

| Rule | Expected result |
|---|---|
| FL01 | Passed |
| FL02 | Passed |
| FL04 | Failed: BuildingTIV |
| FL05 | Not run (FL04) |
| SF01 | Not run (FL04) |
| SF02 | Not run (FL04) |
| SF04 | Not run (FL04) |
| SF05 | Not run (FL04) |
| SF07a | Not run (FL04) |
| SF08 | Not run (FL04) |

### loc_sf01_missing_column.csv

| Rule | Expected result |
|---|---|
| FL01 | Passed |
| FL02 | Passed |
| FL04 | Passed |
| FL05 | Passed |
| SF01 | Failed: LocCurrency |
| SF02 | Passed on the other required fields. Not run (SF01) for LocCurrency |
| SF04 | Passed |
| SF05 | Passed |
| SF07a | Passed |
| SF08 | Passed |

### loc_fl01_bad_encoding.csv

| Rule | Expected result |
|---|---|
| FL01 | Failed: 1 malformed rows, lines 3 |
| FL02 | Not run (FL01) |
| FL04 | Not run (FL01) |
| FL05 | Not run (FL01) |
| SF01 | Not run (FL01) |
| SF02 | Not run (FL01) |
| SF04 | Not run (FL01) |
| SF05 | Not run (FL01) |
| SF07a | Not run (FL01) |
| SF08 | Not run (FL01) |

### loc_fl01_semicolon.csv

| Rule | Expected result |
|---|---|
| FL01 | Failed: 1 malformed rows, lines 1 |
| FL02 | Not run (FL01) |
| FL04 | Not run (FL01) |
| FL05 | Not run (FL01) |
| SF01 | Not run (FL01) |
| SF02 | Not run (FL01) |
| SF04 | Not run (FL01) |
| SF05 | Not run (FL01) |
| SF07a | Not run (FL01) |
| SF08 | Not run (FL01) |

### loc_fl01_broken_quoting.csv

| Rule | Expected result |
|---|---|
| FL01 | Failed: 1 malformed rows, lines 3 |
| FL02 | Not run (FL01) |
| FL04 | Not run (FL01) |
| FL05 | Not run (FL01) |
| SF01 | Not run (FL01) |
| SF02 | Not run (FL01) |
| SF04 | Not run (FL01) |
| SF05 | Not run (FL01) |
| SF07a | Not run (FL01) |
| SF08 | Not run (FL01) |

### loc_null_and_na.csv

| Rule | Expected result |
|---|---|
| FL01 | Passed |
| FL02 | Passed |
| FL04 | Passed |
| FL05 | Passed |
| SF01 | Passed |
| SF02 | Failed: rows 1, 2 |
| SF04 | Passed |
| SF05 | Passed |
| SF07a | Passed |
| SF08 | Passed |

### loc_blank_optional.csv

| Rule | Expected result |
|---|---|
| FL01 | Passed |
| FL02 | Passed |
| FL04 | Passed |
| FL05 | Passed |
| SF01 | Passed |
| SF02 | Passed |
| SF04 | Passed |
| SF05 | Passed |
| SF07a | Passed |
| SF08 | Passed |

### loc_sf01_missing_countrycode.csv

| Rule | Expected result |
|---|---|
| FL01 | Passed |
| FL02 | Passed |
| FL04 | Passed |
| FL05 | Passed |
| SF01 | Failed: CountryCode |
| SF02 | Passed on the other required fields. Not run (SF01) for CountryCode |
| SF04 | Passed |
| SF05 | Passed |
| SF07a | Passed on the other code fields. Not run (SF01) for CountryCode |
| SF08 | Passed |

### loc_blank_line_between_rows.csv

| Rule | Expected result |
|---|---|
| FL01 | Failed: 1 malformed rows, lines 3 |
| FL02 | Not run (FL01) |
| FL04 | Not run (FL01) |
| FL05 | Not run (FL01) |
| SF01 | Not run (FL01) |
| SF02 | Not run (FL01) |
| SF04 | Not run (FL01) |
| SF05 | Not run (FL01) |
| SF07a | Not run (FL01) |
| SF08 | Not run (FL01) |

### loc_fl01_utf16.csv

| Rule | Expected result |
|---|---|
| FL01 | Failed: 1 malformed rows, lines 1 |
| FL02 | Not run (FL01) |
| FL04 | Not run (FL01) |
| FL05 | Not run (FL01) |
| SF01 | Not run (FL01) |
| SF02 | Not run (FL01) |
| SF04 | Not run (FL01) |
| SF05 | Not run (FL01) |
| SF07a | Not run (FL01) |
| SF08 | Not run (FL01) |

### loc_blank_lines_at_end.csv

| Rule | Expected result |
|---|---|
| FL01 | Passed |
| FL02 | Passed |
| FL04 | Passed |
| FL05 | Passed |
| SF01 | Passed |
| SF02 | Passed |
| SF04 | Passed |
| SF05 | Passed |
| SF07a | Passed |
| SF08 | Passed |

### loc_utf8_bom.csv

| Rule | Expected result |
|---|---|
| FL01 | Passed |
| FL02 | Passed |
| FL04 | Passed |
| FL05 | Passed |
| SF01 | Passed |
| SF02 | Passed |
| SF04 | Passed |
| SF05 | Passed |
| SF07a | Passed |
| SF08 | Passed |

### loc_fl01_utf16_no_bom.csv

| Rule | Expected result |
|---|---|
| FL01 | Failed: 1 malformed rows, lines 1 |
| FL02 | Not run (FL01) |
| FL04 | Not run (FL01) |
| FL05 | Not run (FL01) |
| SF01 | Not run (FL01) |
| SF02 | Not run (FL01) |
| SF04 | Not run (FL01) |
| SF05 | Not run (FL01) |
| SF07a | Not run (FL01) |
| SF08 | Not run (FL01) |

### Expected Not run messages

| File | Rule | Message |
|---|---|---|
| loc_row_errors.csv | SF05 | Not run on 4 values in BuildingTIV, ContentsTIV, OtherTIV, YearBuilt: blocked by SF04 (Wrong data type) |
| loc_sf01_missing_column.csv | SF02 | Not run on 3 values in LocCurrency: blocked by SF01 (Required column missing) |
| loc_sf01_missing_countrycode.csv | SF07a | Not run on 3 values in CountryCode: blocked by SF01 (Required column missing) |
| loc_fl01_ragged_rows.csv | SF05 | Not run: blocked by FL01 (File cannot be parsed) |

### How to read these results

- When FL01, FL02 or FL04 fails, the file is stopped or skipped, so every later rule is Not run.
- SF05 is Not run only for the value that failed SF04. Other numeric values in the same row are still range-checked.
- Bad dates are reported by SF08 only, not also by SF04.
