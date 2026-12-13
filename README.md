# Exposure Check

A data-quality checker for insurance exposure files in the Open Exposure Data (OED) format, with an AI agent that writes the report and answers questions about the results.

A personal project, built on my own time with synthetic data, to show how I design and build AI agents that work alongside rule-based code.

**Status:** in progress. The checks, backend, AI agent and web app are built. Demo video and screenshots to come.

<!-- Add the demo video and screenshots here -->

## The problem

Before a catastrophe model is run, someone has to trust the exposure file: the list of insured locations, values and building details. These files often arrive with problems: missing values, wrong codes, dates in the wrong format, extra columns. Basic validators tend to stop at the first error or return a long, flat list that someone then has to work through by hand.

## What it does

1. **Code checks the file.** Every check gives a result for every row: Passed, Failed, Not run (with the reason) or Not applicable. Nothing is hidden, and nothing is filled in or guessed.
2. **An AI agent writes the report.** It reads the results, calls code tools to find where problems cluster, groups related findings and explains them in plain English. Every number in the report comes from the code, not from the AI.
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
    DB --> AGENT
    AGENT <--> SDK
    AGENT <-.-> API
```

Six layers. Governance applies across all of them rather than sitting on top.

| Layer | Purpose | Main components |
|---|---|---|
| **Data** | What the user uploads, and what is kept | File intake, file hash, SQLite database (results, agent log) |
| **Context** | What the system knows about the domain | Rule definitions, OED specification and code lists, report and answer formats |
| **Execution** | Code that does the exact work | FastAPI backend, custom file reader, rules engine, tools the agent can call |
| **Intelligence** | AI that investigates and explains | Agent that writes the report and answers questions |
| **Interface** | How the user works with it | React frontend: upload, report, question box and export |
| **Governance** (across all) | What is checked and logged | Output checks (every figure traced to a tool result), audit log of every agent step, no secrets in the code |

**How a request flows:** a file arrives in the Data layer. The Execution layer reads it and runs the rules, using definitions from the Context layer. The Intelligence layer reads the rule results, investigates by calling Execution tools, and writes the report in a format set by the Context layer. Governance checks the output (every figure cited, format followed, refusals applied) before the Interface shows it. Every step is logged.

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
- **A web app** running locally, pick a sample file or upload one, see the rule results, click a rule to see the rows, read the AI report and ask questions.
- **A React frontend, a FastAPI backend and a SQLite database** that stores results and the agent's log. The uploaded file itself is not stored.
- **An AI agent** that writes the report and answers questions using only figures from the checks.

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
| `report_results` | The rule results for one file |
| `agent_log` | The agent's reports and answers for one submission, with each tool call |

A submission can hold up to four OED files (Location, Account, ReinsInfo and ReinsScope). Slice 1 accepts the Location file only, so each submission holds one file, always typed Location. The file type rule, which reads the column names, is built and tested but switched off (`FILE_TYPE_DETECTION` in `.env`). There are no tables for location or account records.

> **Note:** ERD to be added.

## Error handling

| What goes wrong | What the user sees | What the system does |
|---|---|---|
| The file cannot be read | A warning banner with rule FL01 | Stops checking the file and marks later checks as Not run |
| The AI report fails | "The report could not be generated", the reason and a "Try again" button | Keeps the rule results and logs the failure |
| A question cannot be answered because the agent fails | The reason, with the question kept | Logs the failure |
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
