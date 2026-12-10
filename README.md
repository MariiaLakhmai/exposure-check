# Exposure Check

A data-quality checker for insurance exposure files in the Open Exposure Data (OED) format, with an AI agent that writes the report and answers questions about the results in plain English.

A personal project, built on my own time with synthetic data, to show how I design and build AI agents that work alongside rule-based code.

**Status:** in progress. Requirements written; checks being built.

## The problem

Before a catastrophe model is run, someone has to trust the exposure file: the list of insured locations, values and building details. These files often arrive with problems: missing values, wrong codes, dates in the wrong format, extra columns. Basic validators tend to stop at the first error or return a long, flat list that someone then has to work through by hand.

## What it does

1. **Code checks the file.** Every check gives a result for every row: Passed, Failed, Not run (with the reason) or Not applicable. Nothing is hidden, and nothing is filled in or guessed.
2. **An AI agent writes the report.** It reads the results, calls code tools to find where problems cluster, groups related findings and explains them in plain English. Every number in the report comes from the code, not from the AI.
3. **The user asks questions** about the results, for example "Which fields have the most errors?" or "Why wasn't the range check run on these rows?". The agent answers by calling the same code tools. Every answer gives the rule ID, the rule's output (what is wrong, in which rows, how many) and why, based on the rule's definition. If the results can't answer a question, it says so.
4. **The user reviews and approves** the report before it is exported.

## Design principles

- **Agents analyse, code calculates, users approve.** The AI agent decides what to look at, investigates findings and writes explanations. Every check and every figure comes from code. The user approves anything that leaves the system.
- **Diagnosis, not generation.** The tool never fills in, enriches or guesses a value. It reports what is wrong, how much and where.
- **Refusal-first.** If a check could not run, or the results can't answer a question, the tool says so in fixed wording rather than giving a best guess.
- **Reproducible.** The same file always gives the same results.
- **Upload-first.** Files in. No live connection to other systems.

## Architecture

Six layers. Governance applies across all of them rather than sitting on top.

| Layer | Purpose | Main components |
|---|---|---|
| **Data** | What the user uploads, and what is kept | File intake, file hash, SQLite database (results, agent log, approvals) |
| **Context** | What the system knows about the domain | Rule definitions, OED specification and code lists, report and answer formats |
| **Execution** | Code that does the exact work | FastAPI backend, file reader (ods-tools), rules engine, tools the agent can call |
| **Intelligence** | AI that investigates and explains | Agent that writes the report and answers questions |
| **Interface** | How the user works with it | React frontend: upload, report, question box, approve and export |
| **Governance** (across all) | What is checked and logged | Approvals, output checks (every figure traced to a tool result), audit log of every agent step, no secrets in the code |

**How a request flows:** a file arrives in the Data layer. The Execution layer reads it and runs the rules, using definitions from the Context layer. The Intelligence layer reads the rule results, investigates by calling Execution tools, and writes the report in a format set by the Context layer. Governance checks the output (every figure cited, format followed, refusals applied) before the Interface shows it. Every step is logged.

## In this version

- **Ten file and field checks** on an OED Location file, for example: the file cannot be read, a required column or value is missing, a value has the wrong data type or is out of range, a code is not in the OED list, a date is invalid.
- **A web app**, shown in the demo video: pick a sample file or upload one, see the rule results, click a rule to see the rows, read the AI report, ask questions and approve.
- **A React frontend, a FastAPI backend and a SQLite database** that stores results, the agent's log and approvals. The uploaded file itself is not stored.
- **An AI agent** that writes the report and answers questions using only figures from the checks.

Full details: [docs/requirements/F3-slice1.md](docs/requirements/F3-slice1.md).

## Built with

- Python 3.12, managed with [uv](https://docs.astral.sh/uv/)
- [ods-tools](https://github.com/OasisLMF/ODS_Tools) from Oasis LMF, for the OED specification and code lists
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
