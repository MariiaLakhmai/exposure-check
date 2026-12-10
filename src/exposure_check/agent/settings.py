"""The agent's settings, from .env or the environment. Reading them changes neither."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

ENV_FILE = Path(__file__).parents[3] / ".env"
MODES = ("mock", "pro", "api")
DEFAULT_MODE = "pro"
DEFAULT_MODEL = "claude-sonnet-5-5"


@dataclass(frozen=True)
class Settings:
    mode: str
    model: str
    api_key: str | None = field(default=None, repr=False)  # never printed


def load_settings() -> Settings:
    """A variable set in the Terminal wins over the same one in .env."""
    values = {**dotenv_values(ENV_FILE), **os.environ}
    return Settings(
        mode=(values.get("AI_MODE") or DEFAULT_MODE).strip().lower(),
        model=(values.get("AI_MODEL") or DEFAULT_MODEL).strip(),
        api_key=values.get("ANTHROPIC_API_KEY"),
    )
