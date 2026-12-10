"""The fixed set of questions about the test files (section 13, step 4).

Each is (file, question, rule IDs the answer must cite). No rule IDs means the results
cannot answer it, so the answer must use the fixed wording.
"""

QUESTIONS = [
    ("loc_row_errors.csv", "Which rows fail SF04, and why?", ["SF04"]),
    ("loc_row_errors.csv", "Why was SF05 not run on some rows?", ["SF05", "SF04"]),
    ("loc_row_errors.csv", "Which fields have the most errors?", ["SF08"]),
    ("loc_sf01_missing_column.csv", "What does SF01 mean for this file?", ["SF01"]),
    ("loc_fl01_ragged_rows.csv", "What happened with FL01?", ["FL01"]),
    ("loc_row_errors.csv", "What is the total insured value of all the buildings?", []),
]
