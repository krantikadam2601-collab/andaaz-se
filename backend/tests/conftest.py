from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    """Provide isolated Settings backed by a temporary directory."""
    return Settings(
        local_data_dir=tmp_path / "data",
        max_upload_mb=1,
        cors_origins=["http://localhost:5173"],
    )


@pytest.fixture()
def client(test_settings: Settings) -> TestClient:
    """Create a FastAPI TestClient wired with isolated test settings."""
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app) as test_client:
        yield test_client
