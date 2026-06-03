"""Pytest configuration — in-memory Supabase store for unit tests."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.main import app
from app import supabase_repository as repo


@pytest.fixture(autouse=True)
def memory_supabase():
    store = repo.enable_memory_store()
    yield store
    repo.disable_memory_store()


@pytest.fixture(autouse=True)
def clear_tables(memory_supabase):
    for rows in memory_supabase.values():
        rows.clear()
    memory_supabase["stores"] = [{"id": "ST1008", "name": "Brigade Road", "city": "Bangalore"}]


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c
