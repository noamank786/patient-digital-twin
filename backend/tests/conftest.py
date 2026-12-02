"""Pytest configuration and fixtures."""
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

# Use SQLite for tests (no PostgreSQL required in CI)
TEST_DATABASE_URL = "sqlite:///./test_pdt.db"

os.environ.setdefault("POSTGRES_HOST", "localhost")
os.environ.setdefault("POSTGRES_DB", "patient_digital_twin_test")
os.environ.setdefault("POSTGRES_USER", "pdt_user")
os.environ.setdefault("POSTGRES_PASSWORD", "pdt_password")


@pytest.fixture(scope="session")
def engine():
    from app.db.database import Base
    eng = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
    )

    # Enable FK constraints in SQLite
    @event.listens_for(eng, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # Import all models
    import app.models.models  # noqa
    Base.metadata.create_all(bind=eng)
    yield eng
    Base.metadata.drop_all(bind=eng)
    eng.dispose()
    import os as _os
    import time as _time
    _time.sleep(0.1)  # brief wait for Windows to release file handle
    try:
        if _os.path.exists("test_pdt.db"):
            _os.remove("test_pdt.db")
    except PermissionError:
        pass  # Windows file lock — cleanup on next run


@pytest.fixture(scope="function")
def db(engine):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    yield session
    session.rollback()
    session.close()


@pytest.fixture(scope="function")
def client(db):
    from app.main import app
    from app.db.database import get_db

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()

