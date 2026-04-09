import os

from fastapi.testclient import TestClient


def test_healthcheck_returns_ok() -> None:
    os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"

    from app.core.config import get_settings
    from app.db.session import get_engine

    get_settings.cache_clear()
    get_engine.cache_clear()

    from app.main import app

    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
