# Exposure Check

A data-quality checker for insurance exposure files in the Open Exposure Data (OED) format, with an AI workflow that adds insights, identifies possible root causes and suggests next steps, and an AI agent that answers questions about the results.

A personal project, built on my own time with synthetic data, to show how I design and build AI agents that work alongside rule-based code.

**Status:** first version complete. It checks Location files; more file types are planned.

<!-- Add the demo video and screenshots here -->

## The problem

Catastrophe models estimate the losses that natural events, such as floods, storms and earthquakes, could cause. To do this, they need input data: exposure files that list insured locations, values and building details.

The results, which are generated from the exposure data, are used by (re)insurers to set prices, decide how much risk to take on and hold enough capital. If input files are wrong, the loss analysis results are wrong, and organisations make financial decisions based on inaccurate risk analytics. So someone has to validate the data before the model is run and the decisions are made.

Exposure files often arrive messy. Basic validators return a long flat list of errors with no sense of which issues matter most or what to do about them.

This tool checks every row against fixed rules and reports every result, so users get a structured view of what is wrong, where, to what extent and why, with insights and next steps. It currently covers exposure files for natural perils. Other perils, such as terrorism and cyber, are planned.

## What it does

1. Process exposure files.
2. Code checks the file as per business rules.
3. Code builds the report facts, patterns and verdict. AI adds insights to each top issue (possible root cause, possible impact and next step) and writes a short summary of the whole file: main root causes, overall impact and next steps. Each point names the failed rules it is based on, and code checks that they failed.
4. The user asks questions about the results. The agent answers by calling the same code tools. Every answer gives the rule ID, the rule's output (what is wrong, in which rows, how many) and why, based on the rule's definition. If the results can't answer a question, it says so.

![Diagram: what it does](docs/requirements/F3_slice1_workflow.svg)

## Design principles

- **Code calculates, agents analyse, users decide.** AI adds insights to the report and answers questions. Every check and every figure comes from code.
- **Diagnosis, not generation.** The tool never fills in, enriches or guesses a value. It reports what is wrong, why, how much and where.
- **Refusal-first.** If a check could not run, or the results can't answer a question, the tool says so in fixed wording rather than giving a best guess.
- **Reproducible.** The same file always gives the same results.
- **Upload-first.** Files in. No integrations to other systems to ingest files.

## Architecture

```mermaid
flowchart TB
    UI["Front end (React)"]
    subgraph BE["Backend (Python, FastAPI)"]
        RULES["Rules: find errors"]
        AGENT["AI: report insights (workflow), questions (agent)"]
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

### Conceptual Diagram

| Layer | Purpose | Main components |
|---|---|---|
| **Data** | What the user uploads, and what is kept | File intake, file hash, SQLite database (submissions, files, check results, agent reports) |
| **Context** | What the system knows about the domain | Rule definitions, OED specification and code lists, report and answer formats |
| **Execution** | Code that does the exact work | FastAPI backend, custom file reader, rules engine, report builder, tools the agent can call |
| **Intelligence** | AI that investigates and explains | AI workflow step that adds insights and a summary to the report, and AI agent that answers questions |
| **Interface** | How the user works with it | React frontend: upload, report, question box and export |
| **Governance** (across all) | What is checked and kept | Output checks that show warnings and do not block the report (every figure traced to a tool result, report format checked), the tool calls behind each report are saved, questions and answers are not stored, no secrets in the code |

How a request flows:

- A file arrives in the **Data layer**.
- The **Execution layer** reads it, runs the rules and builds the report, using definitions from the **Context layer**. Code assembles the facts, patterns and verdict in a format set by the **Context layer**.
- The **Intelligence layer** adds insights to each top issue and writes the summary of the whole file, and can call **Execution** tools. Questions go to the AI agent, which calls tools until it can answer.
- **Governance** checks the output (every figure cited, format followed) before the **Interface** shows it. A problem shows as a warning and does not block the report. Refusals are an instruction to the AI, not a code check.
- The tool calls behind each report are saved. Questions and answers are not stored.

```mermaid
flowchart TB
    D["1. Data: file arrives"]
    E["2. Execution: reads file, runs rules, builds report"]
    I["3. Intelligence: AI adds insights"]
    G["4. Governance: checks output, shows warnings"]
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

Full details: [docs/requirements/F3-slice1.md](docs/requirements/F3-slice1.md).

## Data model

The app stores four tables. The uploaded file itself is not stored.

| Table | Holds |
|---|---|
| `oed_set` | One submission: its ID and upload time |
| `oed_file` | One file in a submission: its type, name, hash and row count |
| `check_results` | The check results for one file |
| `agent_report` | Each attempt at the AI report for one submission: ready or failed, the report or the reason it failed, the tool calls behind it, and the model |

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

## AI modes

One setting, `AI_MODE` in `.env`, decides how the agent works.

| Mode | What it does | Cost |
|---|---|---|
| `mock` | Pre-written answers filled in from the check results. No AI is called | None |
| `pro` (default) | Claude through the Claude Agent SDK, using a Claude plan signed in through Claude Code | Uses the plan's limit |
| `api` | Claude through the Anthropic Messages API, with an API key. Built, but tested with fake responses only | Pay per use |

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

## Out of scope

Not in slice 1:

- Account, ReinsInfo and ReinsScope files. These will be added in later releases.
- Publishing online, user accounts and logins. The app runs locally.
- Deleting or searching the Checks & Reports History, and showing past questions and answers (they are not stored).
- Terrorism and cyberattacks exposure files, planned for later.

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

All rights reserved. You may view the code, but not copy, modify or reuse it without permission. See [LICENSE](LICENSE).
