"""Section 10: AI_MODE and AI_MODEL, from .env or the environment."""

import os

import pytest
from agent_helpers import toolbox_for

from exposure_check.agent import AgentError, load_settings, settings, write_report


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("AI_MODE")
    path = tmp_path / ".env"
    monkeypatch.setattr(settings, "ENV_FILE", path)
    return path


def test_default_is_pro_with_opus(env_file):
    loaded = load_settings()
    assert (loaded.mode, loaded.model) == ("pro", "claude-opus-5-5")


def test_reads_the_env_file(env_file):
    env_file.write_text("AI_MODE=mock\nAI_MODEL=claude-sonnet-5-5\n")
    loaded = load_settings()
    assert (loaded.mode, loaded.model) == ("mock", "claude-sonnet-5-5")


def test_reading_the_env_file_does_not_put_a_key_in_the_environment(env_file):
    env_file.write_text("ANTHROPIC_API_KEY=not-a-real-key\n")
    assert load_settings().api_key == "not-a-real-key"
    assert "ANTHROPIC_API_KEY" not in os.environ
    assert "not-a-real-key" not in repr(load_settings())


def test_unknown_mode_is_explained(env_file, tmp_path):
    env_file.write_text("AI_MODE=magic\n")
    with pytest.raises(AgentError, match="must be mock, pro or api, not 'magic'"):
        write_report(toolbox_for(tmp_path, "loc_clean.csv"), load_settings())
