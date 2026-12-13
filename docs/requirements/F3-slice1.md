# F3 slice 1: checks, AI agent and web app for the Location file

Version: 0.8 (draft)

## 1. Goal
Upload one OED Location CSV in a web app. Code checks it and shows what is wrong, where, and what could not be checked. An AI agent writes the report from the results and answers questions about them.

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

## 4. Rules of behaviour
- Never fill in, guess or silently convert a value.
- A rule runs after the rules it depends on. Every rule reports a result for each field it checks: Passed, Failed, Not run (with the blocking rule), Not applicable or Not assessed.
- Same file in, same result out.
- The checks are code. The AI agent never runs a check or calculates a figure.

## 5. Results table (code)
The checks return a results table, one row per rule, field and row, with these columns:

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

The checks write this table to the check_results table in the database (section 8), with the ID of the file they checked. The file column repeats the file name saved in oed_file. The backend, frontend and agent all read it from there.

## 6. Architecture
Runs on my computer only. It is not published online. It is shown through a demo video and screenshots in the README, and by screen-sharing in interviews.

```
React frontend  →  FastAPI backend  →  checks (code) + AI agent
                        ↓
                     SQLite
```

## 7. Backend (FastAPI)
The backend runs the checks, stores results, calls the agent and serves the API. API docs are generated automatically at /docs.

| Endpoint | What it does |
|---|---|
| GET /samples | List the synthetic sample files |
| POST /uploads | Upload a file or choose a sample; run the checks; return the ID of the submission (the oed_set_id, called upload_id in the response) |
| GET /uploads/{id}/results | Rule results: one line per rule with result, severity, counts and message |
| GET /uploads/{id}/results/{rule_id} | Affected rows for one rule |
| GET /uploads/{id}/results.csv | Download the results table (section 5) as CSV |
| GET /uploads/{id}/report | The AI report: pending (not ready yet), ready, or failed with the reason |
| POST /uploads/{id}/report | Try again after the report failed |
| POST /uploads/{id}/questions | Ask the agent a question. The question and the answer are not stored |

The AI report is generated automatically after the checks finish, without the user asking. POST /uploads returns without waiting for the report.

If the report cannot be generated (for example, the usage limit is reached), the API returns a "failed" status with the reason. The rule results are not affected.

## 8. Database (SQLite)
One file, no setup. Accessed through SQLAlchemy, so it can be switched to PostgreSQL by changing one setting.

| Table | Holds |
|---|---|
| oed_set | oed_set_id, upload time. One submission, which can later hold up to four OED files |
| oed_file | oed_file_id, oed_set_id, file type, file name, file hash, row count. One file in a submission |
| check_results | check_result_id, oed_file_id, and the results table (section 5) |
| agent_report | agent_report_id, oed_set_id, status (ready or failed), report, failure_reason, tool_calls (each with inputs and outputs), model, time |

In this slice each submission holds one file, and its file type is always Location. The row count is empty when the file could not be read. There are no tables for location or account records. The uploaded file itself is not stored.

The ID in the API addresses (section 7) is the oed_set_id. A database made before these tables existed is not upgraded: delete it and the app makes a new one.

Each attempt at the AI report is one row in agent_report. If it worked, status is ready, report holds the report and failure_reason is empty. If it failed, status is failed, failure_reason holds the reason and report is empty. "Try again" adds a new row, and the latest row is the one shown. A report that has no row yet is shown as pending.

Questions, answers and the tool calls behind them are not stored anywhere in the database. The app prints unexpected errors in the backend's Terminal window, without the question or the answer. In `pro` mode, Claude Code is told not to save the session on this computer either.

## 9. Frontend (React)
- **Look:** calm, clean and editorial. Warm off-white background, Source Serif 4 for headings and Inter for text (free Google Fonts, bundled with the app), one muted earthy accent colour for buttons and links, generous white space, rounded cards with thin borders and no heavy shadows. It does not copy Anthropic's or Claude's logo, brand fonts or design.
- **Status colours:** soft colours for Failed, Warning, Not run and Passed, always with the text label as well. Text meets accessibility contrast (WCAG AA).
- **Layout:** the file picker at the top, then the warning banner (if any), then the rule results and affected rows on the left, with the AI report and question box on the right. On narrow screens they are stacked.
- **Warning banner:** shown when a Blocking rule fails. It says some checks could not run, and gives each such rule's ID, name and message.
- **Rule names:** users won't remember rule IDs, so the rule name (the Defect column in section 3) is always shown next to the ID, e.g. "SF04 Wrong data type": in the rule list, the affected rows table, the warning banner and the CSV export. The names are read from the rule definitions in code, not typed again in the frontend.
- **Rule descriptions:** each rule in the list has an info icon. Hovering over it or clicking it shows a short plain-English description of the rule, based on its business rule.
- **Sample files:** pick one of the synthetic test files instead of uploading, for demos.
- **Upload** an OED Location CSV. The checks run straight away.
- **Rule results:** one line per rule with its result, severity, counts (Failed, Not run, Not applicable, Passed) and message.
  - Each rule's overall result: Failed if any field failed, otherwise Not run if any was skipped, otherwise Passed.
- **Click a rule** to see the affected rows: rule ID and name, row, field, value, message.
- **Export CSV:** the report on screen is the main output. A secondary button downloads the results table as CSV, one line per rule, field and row, with the columns in section 5, plus rule_name after rule_id.
- **AI report**, written by the agent from the rule results (section 10). It is generated automatically after the checks finish, without the user asking. The screen shows the rule results straight away and the report when it is ready.
  - If the report fails, the screen shows "The report could not be generated" with the reason and a "Try again" button.
- **Question box:** the user asks about the results; the agent answers. Questions and answers are shown on the screen only. They are not stored, and they are gone when the page is reloaded or another file is chosen.
- Under each report and answer, the name of the model that wrote it, in small grey text.
- Nice to have: **download** the report.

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
- It works only through tools: code functions that read the results (the check_results table) and the rule definitions in section 3. For example:
  - summary per rule (result and counts)
  - failures by field
  - failed rows for a rule
  - a rule's definition (business rule, depends on, message)
- **Report:** what is wrong overall, the main issues (most serious first), where they cluster, and what could not be checked.
- **Answers:** every answer gives the rule ID, the rule's output (what is wrong, in which rows, how many) and why, based on the rule's definition.
- Whenever it mentions a rule, in the report or an answer, it gives the rule name with the ID, e.g. "SF04 Wrong data type".
- It never calculates a figure. Every number comes from a tool result.
- If the results can't answer a question, it says so in fixed wording: "This cannot be determined from the check results."
- It does not fix or guess values.
- For a report, every tool call, its inputs and outputs are saved with it in the agent_report table. For a question they are not saved: they are used to check the answer and then dropped.
- The model that wrote each report is saved with it. The model that wrote an answer is shown with the answer and not saved. The name is taken from the response itself, not from `AI_MODEL`. In mock mode it is `mock`.
- Code checks every report and answer: each number written in digits must appear in a tool result or in the question. If one does not, the screen shows a warning naming it. For a report, the check is made when the report is read, from the tool calls saved with it. For an answer, it is made when the answer is written, from that answer's own tool results, and the warning is sent back with the answer.
- Code adds the rule name after any rule ID the agent gives without it.
- If a question cannot be answered because the agent fails (for example, the usage limit is reached), the screen says why and keeps the question in the box. Nothing is stored.

## 11. Integrations
- **ods-tools:** OED field definitions and code lists.
- **Claude Agent SDK** (`pro` mode) and **Anthropic Messages API** (`api` mode): the AI agent.
- **REST API:** between the React frontend and the FastAPI backend.

## 12. Out of scope
Not in this version:
- Other OED files: Account, ReinsInfo and ReinsScope. Only the Location file is checked. There are no checks for the other file types and no checks across files.
- Using the file type rule (section 14). It is built and tested but switched off.
- Publishing online, user accounts and logins.

## 13. Build order and done when

| Step | Build | Done when |
|---|---|---|
| 1 | Checks and the results table | The clean file has no failures; every planted error in answer_key.md is reported with the right rule ID, count and rows |
| 2 | Database and backend API | Submissions, files and results are saved (in oed_set, oed_file and check_results) and returned by every endpoint; API tests pass |
| 3 | Frontend | The rule results and affected rows show for every test file, including Not run |
| 4 | AI agent | For a fixed set of questions about the test files, every number in the answer matches a tool result and the right rule IDs are cited |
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
- The results table gives results per rule, field and row.
- The Not run message is 'Not run on {n} values in {fields}: blocked by {rule} ({reason})', where {reason} is the blocking rule's defect name and fields are listed alphabetically. For example: 'Not run on 4 values in BuildingTIV, ContentsTIV, OtherTIV, YearBuilt: blocked by SF04 (Wrong data type)'. When the whole file is stopped (FL01, FL02, FL04) there are no values to count, so it is 'Not run: blocked by {rule} ({reason})'.
- The rule results on screen give one result per rule: Failed if any field failed, otherwise Not run if any was skipped, otherwise Passed.

### File type
- The file type is worked out from the column names alone, never from the file name or the values. Capitals and surrounding spaces in column names are ignored, as in the checks. The first match in this order wins:
  1. ReinsType is present: ReinsInfo
  2. ReinsNumber is present without ReinsType: ReinsScope
  3. PolNumber is present: Account
  4. LocNumber is present: Location
  5. None of these: unknown
- A file that cannot be read has no column names, so when the rule is on its type is unknown.
- The setting FILE_TYPE_DETECTION (in .env) switches the rule on. It is off by default. While it is off, every file is stored as Location. While it is on, the stored type is whatever the rule returns, including unknown, and no file is rejected because of it.
- Checked against the OED 5.0.0 specification in ods-tools: ReinsType is only in ReinsInfo, and ReinsNumber is required in both ReinsInfo and ReinsScope. PolNumber and LocNumber are also (conditionally required) columns of ReinsScope. The order above handles any ReinsScope file that has its required ReinsNumber column. One that lacks it would be read as Account or Location. The rule is kept as specified.
