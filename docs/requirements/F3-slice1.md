# F3 slice 1 - Requirements: checks, AI workflow, AI agent and web app for the Location file

Version: 1.0 (draft)

## 1. Goal
Upload one OED Location CSV in a web app. Code checks it and shows what is wrong, where, and what could not be checked. An AI workflow writes the report: code builds the facts, patterns and verdict, and the AI adds insights to each top issue. An AI agent answers questions about the results.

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
- Code decides the order of the steps. AI is used in two places only: to write the report insights (AI workflow) and to answer questions (AI agent).

## 5. Check results 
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


## 6. Architecture
Runs on my computer only. It is not published online. It is shown through a demo video and screenshots in the README.

See the [Architecture](../../README.md#architecture) section of the README.

## 7. Backend (FastAPI)
The backend runs the checks, stores check results, calls the agent and serves the API. API docs are generated automatically at /docs.

| Endpoint | What it does |
|---|---|
| GET /samples | List the synthetic sample files |
| POST /oed-sets | Upload a file or choose a sample; run the checks; return the oed_set_id. The report is then written in the background, after the reply |
| GET /oed-sets | List the Checks & Reports History for the sidebar, newest first: each OED set with its upload time (UTC) and its files (file type, name, row count). Only sets whose latest report attempt is ready and with saved check results for at least one file are listed, and only those files. It reads what is saved: it runs no checks and does not call the agent |
| GET /oed-sets/{oed_set_id}/check-results | Check results by rule: one line per rule with result, severity, counts and message. For the screen it also has the fields that failed, a short sentence for a rule that passed, the required columns (SF01 only) and the fixed wording per rule (section 10). The agent's tools do not return these |
| GET /oed-sets/{oed_set_id}/check-results/{rule_id} | Affected rows for one rule |
| GET /oed-sets/{oed_set_id}/check-results.csv | Download one CSV file: the AI report first, then a blank row, then the check results (section 5) |
| GET /oed-sets/{oed_set_id}/report | The AI report: pending (not ready yet), ready, or failed with the reason |
| POST /oed-sets/{oed_set_id}/report | Try again after the report failed |
| POST /oed-sets/{oed_set_id}/questions | Ask the agent a question. The question and the answer are not stored |


## 8. Database (SQLite)
Accessed through SQLAlchemy, so it can be switched to PostgreSQL by changing one setting.

| Table | Holds |
|---|---|
| oed_set | oed_set_id, upload time. One submission, which can later hold up to four OED files |
| oed_file | oed_file_id, oed_set_id, file type, file name, file hash, row count. One file in a submission |
| check_results | check_result_id, oed_file_id, and the check results (section 5) |
| agent_report | agent_report_id, oed_set_id, status (ready or failed), report, failure_reason, tool_calls (each with inputs and outputs: the record of what the report was based on), model, time |

## 9. Frontend Elements
[UI prototype](F3-exposure-check-UI.png): a design mockup. The AI text in it is an example, not real output.

The idea: the **Check results** (left) say everything about one rule. The **AI report** (right) is about the whole file and does not repeat the list of rules.

- **File picker** for sample files, and **Upload Location CSV** button.
- **Check results:** one line per rule: ID and name, severity and result, and a second line. Rules are in two groups that open and close, **File checks** (FL rules) and **Field checks** (SF rules). A new rule appears in its group by the start of its ID.
  - **Totals** next to each group name always count the whole group, whatever the filter or search: "N failed, N passed", plus ", N not run" or ", N N/A" only when there are some.
  - **Counts:** only field checks show Failed, Not run, N/A and Passed counts. File checks show none. An "i" next to "Check results" explains the four results.
  - **Second line:** for a failed field check, the fields that failed; for a failed file check, the rule's message (the first one, and "+N more"); for a rule that passed, a short sentence; for a rule that did not run, "Blocked by SF04 (Wrong data type)"; for a rule with nothing to check, "Nothing to check in this file" (grey, not green).
  - **Filters:** All, Failed and Passed always show. **Not run** and **N/A** show only when some rule has that result. A search finds a rule or a field.
  - **N/A** is how the screen shows "Not applicable". The saved data and the CSV keep the full words.
  - **Opened rule** (click a rule; nothing is open to start with). In this order: **What it checks**; for SF01 the required columns; the **affected rows** (Row number, Field name, Value in file, Result, Message; failed rows first, then rows that did not run); then, for a failed rule, **Possible root cause**, **Possible impact** and **Next** side by side. Each shows the fixed wording for the rule (section 10) straight away. Under it, in a purple box, "AI insight:" with the AI's sentence from the saved report. Only the rules in the report's top 5 issues have one; other rules show no box. While the report is being written the box says "Writing AI insight…". If the report fails, only the fixed wording shows.
  - Failed is red, Passed green, Not run and N/A grey. All severities have the same text colour.
- **AI report** ([format](#report-format)), for the whole file, in this order:
  - **Verdict box:** "Can this file be used for modelling?", the answer (Yes, Not yet or No, with its own colours), and the lines "Biggest blocker" and "Checks not run", which always show, even when they say "None".
  - **Main root causes, Overall impact and Next steps** (numbered). Each has a purple "Written by AI" label. Each point has a button for each failed rule it is based on. A button opens that rule on the left, and clears any filter, search or closed group that hides it.
  - **Patterns:** a table with "Repeated problem" and "Where", each saved line split at its colon.
  - In mock mode the first line says it is a mock, and each summary point and each AI insight says it was not written by AI.
  - A report saved before the Summary existed shows the verdict and the patterns only, with no warning.
  - If the report cannot be laid out (format problems), it is shown as plain text with the warning.
- **Checks & Reports History sidebar:** closed by default. A ☰ button next to the title opens it.
  - Lists previously run checks and reports.
  - Selecting a run shows its checks and report details.
- **Question box:** below the AI report. The user asks about the results and the agent answers.
- **CSV export:** the checks and reports shown on the screen (the report includes the Summary).
- **Phone width (375 px):** no sideways scrolling. Each rule and each affected row is stacked: name and result first, then severity and counts.
- **Accessibility:** status colours always come with a text label (Failed, Warning, Not run, Passed, N/A). Text meets WCAG AA contrast.

## 10. AI workflow and AI agent
- **AI workflow (the report):** code fixes the order of the steps, and AI is used at one set step. This is the path from upload to saved report. The AI writes only the "AI insight" sentences and the Summary of the whole file, in one request. In that step Claude can also call the tools in a loop, but code controls the steps around it, so the report is still an AI workflow.
- **AI agent (the questions):** Claude decides which tool to call next, in a loop, until it can answer. This is the question box.
- Uses Claude only. One setting in `.env`, `AI_MODE`, decides how the agent reaches Claude:

| AI_MODE | How it works | Cost |
|---|---|---|
| `mock` | Pre-written answers, for building and automated tests | None |
| `pro` (default) | Real Claude through the Claude Agent SDK, signed in with my Claude plan through Claude Code | None; uses my plan's usage limit |
| `api` | Real Claude through the Anthropic Messages API with tool use and an API key in `.env`. Built, but switched off | Pay per use, only if switched on |

- The tools are defined once and used by both `pro` and `api`.
- `ANTHROPIC_API_KEY` must not be set in `pro` mode, or the SDK would bill the API instead.
- The agent can use only its own read-only tools: no files, Terminal or web.
- It works only through tools: code functions that read the check results (the check_results table) and the rule definitions in section 3.
- Report: four parts, Top issues, Patterns, Summary and Verdict, in the format below.
- It never calculates, fixes or guesses a value. Every number comes from a tool result.

### Tools
All tools are read-only. They read the check results (the check_results table) and the rule definitions in section 3. They run no check and change no data. They are defined once and used in `pro` and `api` mode. In `mock` mode no Claude is called.

| Tool | Returns | Input | Used by |
|---|---|---|---|
| get_summary | The file checked. For every rule: its ID, name, overall result, severity, counts and messages. Also the totals for the whole file | None | Report code (to check the Summary) and Claude |
| get_failures_by_field | For each field with failures: how many, from which rules and in which rows, most failures first. Also the rows with more than one failure | None | Claude |
| get_failed_rows | The rows one rule failed, with field, value and message, and the rows it could not run on, with the rule that blocked it | rule_id | Claude |
| get_top_issues | The failed rules, most serious first, up to 5. For each: what failed (fields, rows, an example), up to 3 example values and the fixed wording | None | Report code and Claude |
| get_patterns | Rows that fail more than one rule, fields that fail more than one rule, and rules that fail in many different fields | None | Report code and Claude |
| get_verdict | Yes, not yet or no, the biggest blocker, and the checks not run. Decided by code | None | Report code and Claude |
| get_rule_definition | What one rule checks: its name, business rule, severity, the rules it depends on and its message | rule_id | Claude |

### AI workflow: report
The report is written automatically after the checks finish. 

### Report format
The report has four parts. Their headings are on their own lines, in this order: **Top issues**, **Patterns**, **Summary**, **Verdict**. Code writes the headings, the What lines, the fixed wording, Patterns and Verdict. The AI writes only the "AI insight" sentences and the points of the Summary. On the screen, Top issues is shown in the opened rule on the left (the fixed wording and the AI insights), and Patterns, Summary and Verdict on the right.

**Top issues:** up to 5 failed rules, most serious first: Blocking, then Error, then Warning; within a severity the rule affecting the most rows, then the order the rules run. Each issue has:
- **What:** rule ID and name, the fields and rows affected, and an example value.
- **Possible root cause**
- **Possible impact**
- **Next**

Each of the last three has two parts. First the fixed wording for the rule (table below), added by code. Then "AI insight:" and a sentence the AI wrote for this case, from the fields, rows, counts and example values the tools give and the rule's definition. If the AI has nothing to add it writes "None". If more than 5 rules failed, a "Not shown:" line names the others. If no rule failed, the part says "None".

**Patterns:** written by code. Rows that fail more than one rule, fields that fail more than one rule, and a rule that fails in 3 or more different fields. "None" if there are none.

**Summary:** the whole file in three parts, each starting on its own line: "Main root causes:", "Overall impact:" and "Next steps:". Each part has up to 3 points, each starting with "- ". A point covers the whole file (not one rule) and is one or two short sentences that say exactly what is wrong, naming the field, row and value as the tools gave them. A point ends with the IDs of the failed rules it is based on, in square brackets, for example `[SF04, SF08]`. The brackets contain rule IDs only, with no names; this is the one place a rule ID has no name. The AI writes the points in the same request as the insights. Code checks them:
- a point must end with rule IDs, and every rule it names must exist and have failed;
- a part has at most 3 points;
- a part says "None" only when no rule failed. If no rule failed, code writes "None" under each part;
- if the AI leaves a part out, code writes "(missing)" and the format check warns, as for insights.

Reports saved before the Summary existed have no Summary heading. They are still shown, with no warning, without these three parts.

**Verdict:** written by code, in three lines: "Yes.", "Not yet." or "No."; the biggest blocker; and one line on the checks not run ("Checks not run: None." if all ran).

In mock mode the first line says the report is a mock, every AI insight reads "AI insight (mock): not written, no AI was used.", and every Summary point reads "AI summary (mock): not written, no AI was used." The saved report and the CSV keep "(mock)". The screen leaves it out of the label and shows "AI insight: not written, no AI was used."

### Verdict rule
Decided by code, never by the AI:
1. **No** if any Blocking rule failed (FL01, FL02, FL04, SF01). The biggest blocker is the first of them in the order the rules run.
2. **Not yet** if no Blocking rule failed but at least one Error rule failed (SF02, SF04, SF05, SF07a, SF08). The biggest blocker is the Error rule that failed in the most distinct rows. A tie goes to the rule that runs first.
3. **Yes** otherwise: nothing failed, or only the Warning rule (FL05) did. The biggest blocker is "None". This means the file passed the checks. It does not mean the data is correct.

### Fixed wording per rule
Added by code under Possible root cause, Possible impact and Next, in the report and in every failed rule on the screen. It contains no values from the uploaded file. The only digit in it is the 8 in "UTF-8", which reaches the report through the top issues tool, so the number check accepts it.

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

### AI agent: questions
The question box sends the user's question to the agent. No steps are fixed in advance: Claude decides which tool to call next, reads the result and repeats until it can answer.

### Limits
- Claude can take at most 20 turns for one reply in `pro` and `api` mode. This applies to the report (insights and Summary) and to each question.
- In `pro` mode a reply must finish within 300 seconds.
- When a limit is reached, the reply fails and no part of it is used. For the report, the attempt is saved as failed with the reason, and the screen shows "The report could not be generated", the reason and a "Try again" button. For a question, the screen says why and keeps the question in the box. Nothing is stored.
- In `api` mode the reason for the turn limit is "Claude used too many steps without finishing." For the time limit in `pro` mode it is "Claude took too long to reply. Try again."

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
