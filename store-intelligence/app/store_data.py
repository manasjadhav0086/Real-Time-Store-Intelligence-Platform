"""Batch-load store rows from Supabase (parallel + shared across analytics)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from app import supabase_repository as repo


@dataclass(frozen=True)
class StoreDataBundle:
    events: list[dict]
    sessions: list[dict]
    transactions: list[dict]


def load_store_bundle(store_id: str) -> StoreDataBundle:
    with ThreadPoolExecutor(max_workers=3) as pool:
        fe = pool.submit(repo.fetch_events, store_id)
        fs = pool.submit(repo.fetch_sessions, store_id)
        ft = pool.submit(repo.fetch_transactions, store_id)
    return StoreDataBundle(
        events=fe.result(),
        sessions=fs.result(),
        transactions=ft.result(),
    )
