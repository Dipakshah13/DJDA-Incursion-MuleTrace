"""Shared pytest fixtures wired to the PostgreSQL test database (TEST_DATABASE_URL)."""

import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.config import _load_dotenv
from app.database.connection import Base, get_db
from app.main import create_app


@pytest.fixture()
def test_client():
    """Provide a FastAPI TestClient wired to the isolated PostgreSQL test database."""
    _load_dotenv()
    test_url = os.getenv("TEST_DATABASE_URL", "").strip()
    if not test_url:
        raise RuntimeError("TEST_DATABASE_URL must be set in backend/.env for PostgreSQL tests.")

    engine = create_engine(test_url, echo=False)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    app = create_app()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client, TestingSession

    app.dependency_overrides.clear()
    with engine.begin() as conn:
        conn.execute(text("SELECT 1"))
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
