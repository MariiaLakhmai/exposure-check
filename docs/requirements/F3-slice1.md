# F3 slice 1: checks, AI agent and web app for the Location file

Version: 1.0 (draft)

## 1. Goal
Upload one OED Location CSV in a web app. Code checks it and shows what is wrong, where, and what could not be checked. An AI agent writes the report from the check results and answers questions about them.

## 2. Input
- One OED Location file (CSV), uploaded in the web app or picked from the sample files.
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

### File type rule (switched off)
This is not one of the 10 checks and gives no result. It works out which OED file a file is, ready for later versions.
- The file type is worked out from the column names alone, never from the file name or the values. Capitals and surrounding spaces in column names are ignored, as in the checks. The first match in this order wins:
  1. ReinsType is present: ReinsInfo
  2. ReinsNumber is present without ReinsType: ReinsScope
  3. PolNumber is present: Account
  4. LocNumber is present: Location
  5. None of these: unknown
- The setting FILE_TYPE_DETECTION (in .env) switches the rule on. It is off by default. While it is off, every file is stored as Location. While it is on, the stored type is whatever the rule returns, including unknown, and no file is rejected because of it. A file that cannot be read has no column names, so its type is unknown.
- In the OED 5.0.0 specification (ods-tools), PolNumber and LocNumber are also (conditionally required) columns of ReinsScope. A ReinsScope file that lacks its required ReinsNumber column would be read as Account or Location. The rule is kept as specified.

## 4. Rules of behaviour
- Never fill in, guess or silently convert a value.
- A rule runs after the rules it depends on. Every rule reports a result for each field it checks: Passed, Failed, Not run (with the blocking rule), Not applicable or Not assessed.
- Same file in, same result out.
- The checks are code. The AI agent never runs a check or calculates a figure.

## 5. Check results (code)
The checks return the check results, one row per rule, field and row, with these columns:

| Column | Example |
|---|---|
| file | loc_row_errors.csv |
| rule_id | SF04 |
| field | BuildingTIV |
| row | 5 |
| line | (FL01 only) |
| result | Failed / Not run / Not applicable / Passed |
| severity | Error |
| blocked_by | SF04 (only when Not run) |
| value | £260000 |
| message | The rule's message from section 3, filled in. For Not run: see section 14. |

The checks write the check results to the check_results table in the database (section 8), with the ID of the file they checked. The file column repeats the file name saved in oed_file. The backend, frontend and agent all read it from there.

## 6. Architecture
Runs on my computer only. It is not published online. It is shown through a demo video and screenshots in the README.

See the [Architecture](../../README.md#architecture) section of the README.

## 7. Backend (FastAPI)
The backend runs the checks, stores check results, calls the agent and serves the API. API docs are generated automatically at /docs.

| Endpoint | What it does |
|---|---|
| GET /samples | List the synthetic sample files |
| POST /oed-sets | Upload a file or choose a sample; run the checks; return the oed_set_id |
| GET /oed-sets | List the Checks & Reports History for the sidebar, newest first: each OED set with its upload time (UTC) and its files (file type, name, row count). Only sets whose latest report attempt is ready and with saved check results for at least one file are listed, and only those files. It reads what is saved: it runs no checks and does not call the agent |
| GET /oed-sets/{oed_set_id}/check-results | Check results by rule: one line per rule with result, severity, counts and message |
| GET /oed-sets/{oed_set_id}/check-results/{rule_id} | Affected rows for one rule |
| GET /oed-sets/{oed_set_id}/check-results.csv | Download one CSV file: the AI report first, then a blank row, then the check results (section 5) |
| GET /oed-sets/{oed_set_id}/report | The AI report: pending (not ready yet), ready, or failed with the reason |
| POST /oed-sets/{oed_set_id}/report | Try again after the report failed |
| POST /oed-sets/{oed_set_id}/questions | Ask the agent a question. The question and the answer are not stored |

The AI report is generated automatically after the checks finish, without the user asking. POST /oed-sets returns without waiting for the report. The report response also lists any numbers that no tool returned and any format problems (section 10).

**CSV and Excel.** Excel reads a cell that starts with =, +, -, @, a tab or a carriage return as a formula, so the CSV guards against that. It changes the CSV only, never the stored data or the screen:
- In the report lines, a leading "- " bullet is written as "• ". Any other line that starts with one of those characters gets a ' in front.
- In the check results, any text cell that starts with one of those characters gets a ' in front. This covers every text that comes from the uploaded file: the file name, the field (a column name from the file), the value and the message (which can quote the file's values). Plain numbers such as -5 or +7 are left as they are.

If the report cannot be generated (for example, the usage limit is reached), the API returns a "failed" status with the reason. The check results are not affected.

## 8. Database (SQLite)
One file, no setup. Accessed through SQLAlchemy, so it can be switched to PostgreSQL by changing one setting.

| Table | Holds |
|---|---|
| oed_set | oed_set_id, upload time. One submission, which can later hold up to four OED files |
| oed_file | oed_file_id, oed_set_id, file type, file name, file hash, row count. One file in a submission |
| check_results | check_result_id, oed_file_id, and the check results (section 5) |
| agent_report | agent_report_id, oed_set_id, status (ready or failed), report, failure_reason, tool_calls (each with inputs and outputs), model, time |

## 9. Frontend (React)
- **Layout:** the file picker at the top, then the warning banner (if any), then the check results and affected rows on the left, with the AI report and question box on the right. On narrow screens they are stacked.
- **File upload and samples:** upload an OED Location CSV or pick a synthetic sample file. The checks run straight away.
- **Warning banner:** shown when a Blocking rule fails. It says some checks could not run, and gives each such rule's ID, name and message.
- **Check results:** one line per rule with its result, severity, counts (Failed, Not run, Not applicable, Passed) and message. The overall result is Failed if any field failed, otherwise Not run if any was skipped, otherwise Passed. Each rule shows its name next to its ID, e.g. "SF04 Wrong data type", and has an info icon with a short plain-English description.
- **Affected rows:** click a rule to see its rule ID and name, row, field, value and message.
- **AI report:** written from the check results (section 10), automatically after the checks finish. A warning under it lists any numbers that are not in the check results and any format problems. If it fails, the screen shows "The report could not be generated", the reason and a "Try again" button.
- **How the report is shown:** the screen reads the report text from section 10 and lays it out for scanning. It changes only how the report looks, not its headings, order, checks or the CSV.
  - The three parts have headings: Top issues, Patterns and Verdict.
  - Each top issue is a card with the rule ID and name as its title and a severity badge: Blocking (red fill), Error (red outline) or Warning (amber fill). The badge always has its text.
  - The labels What, Possible root cause, Possible impact and Next are bold.
  - The AI insight is in its own tinted box under the fixed wording, with its label ("AI insight", or "AI insight (mock)" in mock mode).
  - The Verdict shows the question "Can this file be used for modelling?" and then the answer, Yes, Not yet or No, highlighted by outcome (green, amber, red) with the words as well as the colour. The other verdict lines follow it. The question is the only wording the screen adds to the report.
  - Field names, row numbers and example values in the lines written by code are lightly highlighted. The AI's insight text is not highlighted.
  - Everything is drawn as plain text. Text from the AI or from the file is never rendered as HTML.
  - If the report has format problems, or its text does not match the format exactly, the screen shows it as plain text with the warning.
- **Checks & Reports History sidebar:** closed by default. A ☰ button next to the title opens it. The button has the accessible label "Open Checks & Reports History", says whether the panel is open, and works with Tab, Enter and Space. The panel slides over the page with a dimmed backdrop and has the heading "Checks & Reports History". It closes with its Close button, with the Esc key or by clicking the backdrop. While it is open, focus stays inside it, and when it closes, focus goes back to the ☰ button.
  - It lists the OED sets from GET /oed-sets (section 7), newest first, fetched each time it opens. Each shows the upload date and time as saved, in UTC (for example "13 Dec 2026, 22:36 UTC"), and a button for each of its files with the file type, the file name and the row count ("row count unknown: the file could not be read" if it is empty). Today a set has one file. The list is built so that a set can hold more files later. The set now on screen is marked.
  - A set is listed only when its report is ready and it has saved check results. A set whose report is pending or failed is not listed, but the current upload still shows its status and "Try again" on the main screen (see AI report).
  - Choosing a file closes the panel and shows that set's saved check results and its report in the usual places, with the line "Showing the history entry from <date and time>. It was not run again." Nothing is run again, no upload is made and the agent is not called. The Export CSV button stays, because it only reads saved data. The question box is not shown for a saved check, and past questions and answers are not shown (they are not stored). Uploading a new file replaces what is shown.
  - If the history is empty, the panel says "Nothing in the history yet." There is no delete and no search.
- **Question box:** the user asks about the results and the agent answers. Questions and answers are shown on screen only and are gone when the page is reloaded or another file is chosen.
- **CSV export:** a secondary button downloads one file, check_results_{oed_set_id}.csv. It starts with the AI report, one row per paragraph or bullet, each with a label in the first column: the status (ready, pending or failed), the model that wrote it, the report lines, and any warnings (numbers that no tool returned, format problems). A pending report says it is not ready yet, and a failed one gives its reason. Then comes a blank row, then the check results, one line per rule, field and row, with the columns in section 5 and rule_name after rule_id. The CSV is made safe for Excel (section 7): bullets are written as "•" and text that Excel could read as a formula gets a ' in front.
- **Accessibility:** status colours always come with the text label (Failed, Warning, Not run, Passed), and text meets WCAG AA contrast.

## 10. AI agent
- Uses Claude only. One setting in `.env`, `AI_MODE`, decides how the agent reaches Claude:

| AI_MODE | How it works | Cost |
|---|---|---|
| `mock` | Pre-written answers, for building and automated tests | None |
| `pro` (default) | Real Claude through the Claude Agent SDK, signed in with my Claude plan through Claude Code | None; uses my plan's usage limit |
| `api` | Real Claude through the Anthropic Messages API with tool use and an API key in `.env`. Built, but switched off | Pay per use, only if switched on |

- The tools are defined once and used by both `pro` and `api`.
- `ANTHROPIC_API_KEY` must not be set in `pro` mode, or the SDK would bill the API instead.
- `api` mode is tested with fake API responses only. No real API calls are made until I switch it on.
- The model name is set in `.env` as `AI_MODEL`. If it is not set, `claude-sonnet-5-5`.
- The agent can use only its own read-only tools: no files, Terminal or web.
- It works only through tools: code functions that read the check results (the check_results table) and the rule definitions in section 3. For example:
  - summary per rule (result and counts)
  - failures by field
  - failed rows for a rule
  - a rule's definition (business rule, depends on, message)
  - top issues: the failed rules, most serious first, up to 5, with the fields, rows and example values, and the fixed wording below
  - patterns: facts found by code (see Report format)
  - verdict: yes, not yet or no, the biggest blocker, and the checks not run
- **Report:** three parts, Top issues, Patterns and Verdict, in the format below.
- **Answers:** every answer gives the rule ID, the rule's output (what is wrong, in which rows, how many) and why, based on the rule's definition.
- Whenever it mentions a rule, in the report or an answer, it gives the rule name with the ID, e.g. "SF04 Wrong data type".
- It never calculates a figure. Every number comes from a tool result.
- If the check results can't answer a question, it says so in fixed wording: "This cannot be determined from the check results."
- It does not fix or guess values.
- For a report, every tool call, its inputs and outputs are saved with it in the agent_report table. For a question they are not saved: they are used to check the answer and then dropped.
- The model that wrote each report is saved with it. The model that wrote an answer is shown with the answer and not saved. The name is taken from the response itself, not from `AI_MODEL`. In mock mode it is `mock`.
- Code checks every report and answer: each number written in digits must appear in a tool result or in the question. If one does not, the screen shows a warning naming it. For a report, the check is made when the report is read, from the tool calls saved with it. For an answer, it is made when the answer is written, from that answer's own tool results, and the warning is sent back with the answer.
- Code adds the rule name after any rule ID the agent gives without it.
- If a question cannot be answered because the agent fails (for example, the usage limit is reached), the screen says why and keeps the question in the box. Nothing is stored.

### Report format
The report has three parts. Their headings are on their own lines, in this order: **Top issues**, **Patterns**, **Verdict**. Code writes the headings, the What lines, the fixed wording, Patterns and Verdict. The AI writes only the "AI insight" sentences.

**Top issues:** up to 5 failed rules, most serious first: Blocking, then Error, then Warning; within a severity the rule affecting the most rows, then the order the rules run. Each issue has:
- **What:** rule ID and name, the fields and rows affected, and an example value.
- **Possible root cause**
- **Possible impact**
- **Next**

Each of the last three has two parts. First the fixed wording for the rule (table below), added by code. Then "AI insight:" and a sentence the AI wrote for this case, from the fields, rows, counts and example values the tools give and the rule's definition. If the AI has nothing to add it writes "None". If more than 5 rules failed, a "Not shown:" line names the others. If no rule failed, the part says "None".

**Patterns:** written by code. Rows that fail more than one rule, fields that fail more than one rule, and a rule that fails in 3 or more different fields. "None" if there are none.

**Verdict:** written by code, in three lines: "Yes.", "Not yet." or "No."; the biggest blocker; and one line on the checks not run ("Checks not run: None." if all ran).

In mock mode the first line says the report is a mock, and every AI insight reads "AI insight (mock): not written, no AI was used."

### Verdict rule
Decided by code, never by the AI:
1. **No** if any Blocking rule failed (FL01, FL02, FL04, SF01). The biggest blocker is the first of them in the order the rules run.
2. **Not yet** if no Blocking rule failed but at least one Error rule failed (SF02, SF04, SF05, SF07a, SF08). The biggest blocker is the Error rule that failed in the most distinct rows. A tie goes to the rule that runs first.
3. **Yes** otherwise: nothing failed, or only the Warning rule (FL05) did. The biggest blocker is "None". This means the file passed the checks. It does not mean the data is correct.

### Fixed wording per rule
Added by code under Possible root cause, Possible impact and Next. It contains no values from the uploaded file. The only digit in it is the 8 in "UTF-8", which reaches the report through the top issues tool, so the number check accepts it.

| Rule | Possible root cause | Possible impact | Next |
|---|---|---|---|
| FL01 | Lines with a different number of values from the header, often a stray comma or quote. | No location can be used. The file cannot be read, so no other check ran. | Ask the sender for a re-export as UTF-8, comma-separated text, and tell them which lines failed. |
| FL02 | The export ran before any data was added. | There are no locations to model. | Ask the sender whether the file was exported before any data was added. |
| FL04 | A column was added twice during the export. | The values of the duplicated field cannot be told apart, so no later check ran. | Ask the sender which column is correct, and for a file with one column per field. |
| FL05 | A helper or notes column left in the export. | The extra column is ignored, so nothing in it reaches the model. | Ask the sender whether the column is needed and, if so, which OED field it should be. |
| SF01 | The column was left out of the export settings. | Without this required column the model has no value for the field in any location, and the checks that depend on it did not run. | Ask the sender for a file that includes the column. |
| SF02 | The source system does not hold the value, or the export dropped it. | These locations are left out of every calculation that needs the field. | Ask the sender to supply the missing values from their source system. |
| SF04 | The values were exported with formatting, or typed by hand. | These values cannot be read as the type OED expects, so they cannot be used as written. The range check could not run on them. | Ask the sender how these values were exported (for example with currency symbols or thousands separators) and for a re-export in plain numbers. |
| SF05 | A typing slip, or a wrong sign or unit. | These values are outside the range OED allows, so they cannot be trusted as they are. | Ask the sender to confirm these values against their source system. |
| SF07a | Local or older codes rather than OED codes. | The location may not match the model's data for this field. | Ask the sender which code list these values came from, and whether they were mapped to OED codes. |
| SF08 | Dates exported in a local format. | The location may be assigned to the wrong policy period. | Ask the sender which date format their system exports, and for dates written as YYYY-MM-DD. |

### Checks on the report
All are done by code when the report is read. A problem shows as a warning under the report. The report is still shown.
- Every number written in digits must appear in a tool result (see above).
- The three headings are present, each on its own line, in order.
- No part is empty. A part with nothing to say contains "None", and "None" is not used when the tools found something.
- Each issue has What, Possible root cause, Possible impact and Next in that order, and each of the last three has an AI insight.
- The report was built from the top issues, patterns and verdict tools.

Code cannot check that an AI insight avoids suggesting a replacement value in words. The AI is told never to. A replacement value written in digits is caught by the number check.

## 11. Integrations
- **ods-tools:** OED field definitions and code lists.
- **Claude Agent SDK** (`pro` mode) and **Anthropic Messages API** (`api` mode): the AI agent.
- **REST API:** between the React frontend and the FastAPI backend.

## 12. Out of scope
Not in this version:
- Other OED files: Account, ReinsInfo and ReinsScope. Only the Location file is checked. There are no checks for the other file types and no checks across files.
- Deleting or searching the Checks & Reports History, and showing past questions and answers (they are not stored).
- Using the file type rule (section 3). It is built and tested but switched off.
- Publishing online, user accounts and logins.

## 13. Build order and done when

| Step | Build | Done when |
|---|---|---|
| 1 | Checks and the check results | The clean file has no failures; every planted error in answer_key.md is reported with the right rule ID, count and rows |
| 2 | Database and backend API | Submissions, files and check results are saved (in oed_set, oed_file and check_results) and returned by every endpoint; API tests pass |
| 3 | Frontend | The check results and affected rows show for every test file, including Not run |
| 4 | AI agent | For a fixed set of questions about the test files, every number in the answer matches a tool result and the right rule IDs are cited. The report for every test file passes the format check |
| 5 | Demo | A 2-minute demo video and screenshots are in the README |

All tests pass at every step.

## 14. Decisions

### Which rules run
- If FL02 fails (no rows), all later rules are Not run, including FL04, FL05 and SF01.
- If FL04 fails (duplicate column), all later rules are Not run, including FL05.
- If a value fails SF04, SF05 is Not run for that value only. Other numeric values in the same row are still range-checked.
- An invalid date is reported by SF08 only, not by SF04 as well.
- If a required column is missing, SF02 is Not run for that field and still runs on the other required fields.
- SF02 treats the text NULL (any capitals) as blank. N/A, NA and other text are kept as real values and judged by the type and code checks.
- Empty lines at the end of a file are ignored. An empty line between data rows is a malformed row (FL01).
- Files must be UTF-8, with or without a byte order mark (Excel adds one). Any other encoding fails FL01.

### Reporting
- Row numbers are data rows: row 1 is the first row under the header. FL01 is the exception and reports line numbers in the file (the header is line 1).
- The check results give a result per rule, field and row.
- The Not run message is 'Not run on {n} values in {fields}: blocked by {rule} ({reason})', where {reason} is the blocking rule's defect name and fields are listed alphabetically. For example: 'Not run on 4 values in BuildingTIV, ContentsTIV, OtherTIV, YearBuilt: blocked by SF04 (Wrong data type)'. When the whole file is stopped (FL01, FL02, FL04) there are no values to count, so it is 'Not run: blocked by {rule} ({reason})'.
- The check results on screen give one result per rule: Failed if any field failed, otherwise Not run if any was skipped, otherwise Passed.
