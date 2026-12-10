"""The backend API (section 7 of the requirements).

Start it with:  uv run uvicorn --factory exposure_check.api:create_app
"""

from pathlib import Path

from fastapi import APIRouter, FastAPI

from .db import open_database

SAMPLES = Path(__file__).parents[2] / "testdata"

router = APIRouter()


def create_app(database_url: str | None = None) -> FastAPI:
    app = FastAPI(title="Exposure Check")
    app.state.engine = open_database(database_url)
    app.include_router(router)
    return app


def sample_names() -> list[str]:
    return sorted(p.name for p in SAMPLES.glob("*.csv"))


@router.get("/samples")
def list_samples() -> list[str]:
    """List the synthetic sample files."""
    return sample_names()
