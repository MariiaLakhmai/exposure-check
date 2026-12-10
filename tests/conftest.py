import pytest
from fastapi.testclient import TestClient

from exposure_check.api import create_app


@pytest.fixture
def app(tmp_path):
    """The API with its own empty database, thrown away after the test."""
    return create_app(f"sqlite:///{tmp_path / 'test.db'}")


@pytest.fixture
def client(app):
    return TestClient(app)
