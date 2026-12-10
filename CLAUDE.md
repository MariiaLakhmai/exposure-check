# Project rules

- Python 3.12, managed with uv. Use `uv add` and `uv run`.
- Requirements are in docs/requirements/. Build only what they say; ask if unclear.
- Never impute, guess or silently convert data values.
- Checks are deterministic code. No AI calls unless the requirements say so.
- Use synthetic data only.
- Write a test for every rule. Run `uv run pytest` before saying a task is done.
- I am not a developer by background: explain changes in plain English.
- This repo is public: use only synthetic or public data. Never add files from outside this repo.
- API keys live in `.env`, which must be in `.gitignore`. Never print or commit keys.
