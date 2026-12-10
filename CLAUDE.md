# Project rules

- Python 3.12, managed with uv. Use `uv add` and `uv run`.
- Backend (FastAPI) and checks in src/exposure_check/. Frontend (React, Vite, TypeScript) in frontend/, managed with npm.
- Database: SQLite through SQLAlchemy. The database file is not committed.
- Requirements are in docs/requirements/. Build only what they say; ask if unclear.
- Never impute, guess or silently convert data values.
- Checks are deterministic code. No AI calls unless the requirements say so.
- Use synthetic data only.
- Write a test for every rule. Run `uv run pytest` before saying a task is done.
- I am not a developer by background: explain changes in plain English.
- This repo is public: use only synthetic or public data. Never add files from outside this repo.
- The agent has three modes, set by AI_MODE in .env: mock, pro (default, Claude Agent SDK with my Claude plan login) and api (Anthropic Messages API). Never make real API calls or ask for an API key; test api mode with fake responses only. Never set ANTHROPIC_API_KEY.
- `.env` must stay in `.gitignore`. Never print or commit secrets.
