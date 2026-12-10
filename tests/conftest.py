import pytest
from fastapi.testclient import TestClient

from exposure_check.agent import api_mode, pro, settings
from exposure_check.api import create_app


@pytest.fixture(autouse=True)
def mock_mode(tmp_path, monkeypatch):
    """Every test runs the agent in mock mode and ignores your own .env file."""
    monkeypatch.setattr(settings, "ENV_FILE", tmp_path / "no.env")
    monkeypatch.setenv("AI_MODE", "mock")
    monkeypatch.delenv("AI_MODEL", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    def no_real_calls(*args, **kwargs):
        raise AssertionError("A test tried to call the real Claude.")

    monkeypatch.setattr(pro, "query", no_real_calls)
    monkeypatch.setattr(api_mode, "new_client", no_real_calls)


@pytest.fixture
def app(tmp_path):
    """The API with its own empty database, thrown away after the test."""
    return create_app(f"sqlite:///{tmp_path / 'test.db'}")


@pytest.fixture
def client(app):
    return TestClient(app)
