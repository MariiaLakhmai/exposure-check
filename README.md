# Exposure Check

A data-quality checker for insurance exposure files in the Open Exposure Data (OED) format, with an AI agent that writes the report and answers questions about the results.

A personal project, built on my own time with synthetic data, to show how I design and build AI agents that work alongside rule-based code.

**Status:** in progress. The checks, backend, AI agent and web app are built. Demo video and screenshots to come.

<!-- Add the demo video and screenshots here -->

## The problem

Catastrophe models estimate the losses that natural events, such as floods, storms and earthquakes, could cause. To do this, they need input data: exposure files that list insured locations, values and building details etc.

The modelling results, which are generated from the exposure data, are used by (re)insurers to set prices, decide how much risk to take on and hold enough capital. If input files are wrong, the loss analysis results are wrong, and organisations make financial decisions based on an inaccurate risk analytics. So someone has to validate the data before the model is run and the decisions are made.

Exposure files often arrive with missing values, wrong codes, dates in the wrong format and extra columns. Basic validators return a long, flat list of errors that someone then has to work through by hand, with no sense of which issues matter most or what to do about them. That is slow and errors can still reach the model, which means the loss estimates can't be trusted.

This tool checks every row against fixed rules and reports every result, so users get a structured view of what is wrong, where, to what extent and why, with insights and next steps. It currently covers exposure files for natural perils. Other perils, such as terrorism and cyber, are planned.

## What it does

1. **Code checks the file.** Every check gives a result for every row: Passed, Failed, Not run (with the reason) or Not applicable. Nothing is hidden, and nothing is filled in or guessed.
2. **The report has three parts: top issues, patterns and a verdict.** Code picks the top issues, finds the patterns and decides the verdict, using fixed wording for each rule. The AI agent adds a short, labelled "AI insight" to each issue, by calling the same code tools. Every number in the report comes from the code, not from the AI.
3. **The user asks questions** about the results, for example "Which fields have the most errors?" or "Why wasn't the range check run on these rows?". The agent answers by calling the same code tools. Every answer gives the rule ID, the rule's output (what is wrong, in which rows, how many) and why, based on the rule's definition. If the results can't answer a question, it says so.

## Design principles

- **Agents analyse, code calculates, users decide.** The AI agent decides what to look at, investigates findings and writes explanations. Every check and every figure comes from code.
- **Diagnosis, not generation.** The tool never fills in, enriches or guesses a value. It reports what is wrong, how much and where.
- **Refusal-first.** If a check could not run, or the results can't answer a question, the tool says so in fixed wording rather than giving a best guess.
- **Reproducible.** The same file always gives the same results.
- **Upload-first.** Files in. No live connection to other systems.

## Architecture

```mermaid
flowchart TB
    UI["Front end (React)"]
    subgraph BE["Backend (Python, FastAPI)"]
        RULES["Rules: find errors"]
        AGENT["AI agent: explains errors"]
    end
    DB[("SQLite")]
    SDK["Claude Agent SDK (default)"]
    API["Anthropic API (optional)"]
    UI <--> BE
    RULES --> DB
    DB <--> AGENT
    AGENT <--> SDK
    AGENT <-.-> API
```

Six layers. Governance applies across all of them rather than sitting on top.

| Layer | Purpose | Main components |
|---|---|---|
| **Data** | What the user uploads, and what is kept | File intake, file hash, SQLite database (submissions, files, check results, agent reports) |
| **Context** | What the system knows about the domain | Rule definitions, OED specification and code lists, report and answer formats |
| **Execution** | Code that does the exact work | FastAPI backend, custom file reader, rules engine, tools the agent can call |
| **Intelligence** | AI that investigates and explains | Agent that writes the report and answers questions |
| **Interface** | How the user works with it | React frontend: upload, report, question box and export |
| **Governance** (across all) | What is checked and kept | Output checks (every figure traced to a tool result, report format checked), the tool calls behind each report are saved, questions and answers are not stored, no secrets in the code |

**How a request flows:** a file arrives in the Data layer. The Execution layer reads it and runs the rules, using definitions from the Context layer. The Intelligence layer reads the check results, investigates by calling Execution tools, and writes the report in a format set by the Context layer. Governance checks the output (every figure cited, format followed, refusals applied) before the Interface shows it. The tool calls behind each report are saved. Questions and answers are not stored.

```mermaid
flowchart TB
    D["1. Data: file arrives"]
    E["2. Execution: reads file, runs rules"]
    I["3. Intelligence: investigates, writes report"]
    G["4. Governance: checks output"]
    UI["5. Interface: shows report"]
    C["Context: rules and formats"]
    D --> E
    E <--> I
    I --> G
    G --> UI
    C -.-> E
    C -.-> I
```

## In this version

- **10 file and field checks** on an OED Location file, for example: the file cannot be read, a required column or value is missing, a value has the wrong data type or is out of range, a code is not in the OED list, a date is invalid.
- **A web app** running locally, pick a sample file or upload one, see the check results, click a rule to see the rows, read the AI report and ask questions. A sidebar called Checks & Reports History (opened with the ☰ button) lists earlier checks that have a ready report, so you can look at them again. Opening one shows the saved results and report and does not run anything again.
- **A React frontend, a FastAPI backend and a SQLite database** that stores submissions, files, results and the AI reports. The uploaded file itself is not stored, and neither are the questions you ask or the answers.
- **An AI agent** that adds insights to the report and answers questions using only figures from the checks.

Full details: [docs/requirements/F3-slice1.md](docs/requirements/F3-slice1.md).

## AI modes

One setting, `AI_MODE` in `.env`, decides how the agent works.

| Mode | What it does | Cost |
|---|---|---|
| `mock` | Pre-written answers filled in from the check results. No AI is called | None |
| `pro` (default) | Claude through the Claude Agent SDK, using a Claude plan signed in through Claude Code | Uses the plan's limit |
| `api` | Claude through the Anthropic Messages API, with an API key. Built, but tested with fake responses only | Pay per use |

## Data model

The app stores four tables. The uploaded file itself is not stored.

| Table | Holds |
|---|---|
| `oed_set` | One submission: its ID and upload time |
| `oed_file` | One file in a submission: its type, name, hash and row count |
| `check_results` | The check results for one file |
| `agent_report` | Each attempt at the AI report for one submission: ready or failed, the report or the reason it failed, the tool calls behind it, and the model |

A submission can hold up to four OED files (Location, Account, ReinsInfo and ReinsScope). Slice 1 accepts the Location file only, so each submission holds one file, always typed Location. The file type rule, which reads the column names, is built and tested but switched off (`FILE_TYPE_DETECTION` in `.env`). There are no tables for location or account records.

Questions and answers are not stored anywhere in the database. They are shown on screen and are gone when the page is reloaded or another file is chosen. The same goes for the tool calls behind an answer: they are used to check its numbers and then dropped.

```mermaid
erDiagram
    oed_set ||--|{ oed_file : "holds up to 4"
    oed_file ||--o{ check_results : has
    oed_set ||--o{ agent_report : has

    oed_set {
        int oed_set_id PK
        text uploaded_at
    }
    oed_file {
        int oed_file_id PK
        int oed_set_id FK
        text file_type
        text file_name
        text file_hash
        int row_count
    }
    check_results {
        int check_result_id PK
        int oed_file_id FK
        text file
        text rule_id
        text field
        int row
        int line
        text result
        text severity
        text blocked_by
        text value
        text message
    }
    agent_report {
        int agent_report_id PK
        int oed_set_id FK
        text status
        text report
        text failure_reason
        json tool_calls
        text model
        text created_at
    }
```

## Error handling

| What goes wrong | What the user sees | What the system does |
|---|---|---|
| The file cannot be read | A warning banner with rule FL01 | Stops checking the file and marks later checks as Not run |
| The AI report fails | "The report could not be generated", the reason and a "Try again" button | Keeps the check results and saves the failure as a failed report |
| A question cannot be answered because the agent fails | The reason, with the question kept in the box | Stores nothing |
| The results cannot answer a question | "This cannot be determined from the check results." | The agent is instructed to use this fixed wording |
| The AI writes a number that no tool returned | A warning naming the number | Code checks every number written in digits |

## Testing

- **Checks:** tested against synthetic files with planted errors.
- **Backend and database:** automated API and database tests.
- **Agent:** tools and output checks are tested, and a fixed set of questions runs in `mock` mode. `api` mode uses fake responses. These tests do not measure the quality of real Claude answers.
- **Web app:** browser tests, including accessibility, run in `mock` mode.

```
uv run pytest
cd frontend && npx playwright install && npm test
```

## Out of scope

Not in slice 1:

- Account, ReinsInfo and ReinsScope files. These will be added in later releases.
- Publishing online, user accounts and logins. The app runs locally.
- Deleting or searching the Checks & Reports History, and showing past questions and answers (they are not stored).

## Limitations

- Invalid codes are checked for CountryCode, OccupancyCode and ConstructionCode only.
- No synonym list yet for columns that are not OED fields.
- The number check covers numbers written in digits, not numbers written as words.

## Built with

- Python 3.12, managed with [uv](https://docs.astral.sh/uv/)
- [ods-tools](https://github.com/OasisLMF/ODS_Tools) from Oasis LMF, for the OED field rules and code lists only.
- [React](https://react.dev), for the frontend
- [FastAPI](https://fastapi.tiangolo.com), for the backend
- SQLite, for the database
- Anthropic's Claude, for the agent: the [Claude Agent SDK](https://docs.claude.com/en/docs/agent-sdk/overview) or the Anthropic Messages API with tool use, switched with one setting
- Built with [Claude Code](https://claude.com/claude-code)

## Data

This repository uses synthetic test data only. It contains no real exposure data.

## Author

Mariia Lakhmai

## Licence

All rights reserved. You may view the code, but not copy, modify or reuse it without permission.
