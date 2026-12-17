import os
import tempfile
from pathlib import Path

TEST_STORAGE = Path(tempfile.mkdtemp(prefix="aralaccess_test_"))
os.environ["DATABASE_PATH"] = str(TEST_STORAGE / "test.db")
os.environ["WARMUP_ON_STARTUP"] = "false"
os.environ["LOG_LEVEL"] = "WARNING"

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.concepts.detector import concept_detector
from app.services.context.store import context_store
from app.services.translation.manager import translation_manager
from app.storage import database
from tests.helpers import StubTranslationProvider


@pytest.fixture(scope="session", autouse=True)
def init_database():
    database.init_db()
    yield


@pytest.fixture()
def client():
    context_store.reset()
    concept_detector.reset()
    translation_manager._cache._store.clear()
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def stub_provider(monkeypatch):
    provider = StubTranslationProvider()
    monkeypatch.setattr(translation_manager, "_provider", provider)
    return provider