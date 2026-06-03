"""In-memory Supabase stand-in for unit tests only."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any


@dataclass
class MemoryResponse:
    data: list[dict]
    count: int | None = None


class MemoryClient:
    def __init__(self, store: dict[str, list[dict]]):
        self._store = store

    def table(self, name: str) -> "MemoryTable":
        self._store.setdefault(name, [])
        return MemoryTable(self._store, name)


class MemoryTable:
    def __init__(self, store: dict[str, list[dict]], name: str):
        self._store = store
        self._name = name
        self._filters: list[tuple[str, str, Any]] = []
        self._order: tuple[str, bool] | None = None
        self._limit: int | None = None
        self._count_exact = False
        self._mutation: dict | None = None

    def select(self, _columns: str = "*", count: str | None = None) -> "MemoryTable":
        if count == "exact":
            self._count_exact = True
        return self

    def eq(self, col: str, val: Any) -> "MemoryTable":
        self._filters.append(("eq", col, val))
        return self

    def gte(self, col: str, val: Any) -> "MemoryTable":
        self._filters.append(("gte", col, val))
        return self

    def gt(self, col: str, val: Any) -> "MemoryTable":
        self._filters.append(("gt", col, val))
        return self

    def is_(self, col: str, val: Any) -> "MemoryTable":
        self._filters.append(("is", col, val))
        return self

    def in_(self, col: str, vals: list) -> "MemoryTable":
        self._filters.append(("in", col, vals))
        return self

    def order(self, col: str, desc: bool = False) -> "MemoryTable":
        self._order = (col, desc)
        return self

    def limit(self, n: int) -> "MemoryTable":
        self._limit = n
        return self

    def upsert(self, row: dict, on_conflict: str | None = None) -> "MemoryTable":
        self._mutation = {"op": "upsert", "row": row, "on_conflict": on_conflict}
        return self

    def insert(self, row: dict) -> "MemoryTable":
        self._mutation = {"op": "insert", "row": row}
        return self

    def update(self, row: dict) -> "MemoryTable":
        self._mutation = {"op": "update", "row": row}
        return self

    def delete(self) -> "MemoryTable":
        self._mutation = {"op": "delete"}
        return self

    def _filtered(self) -> list[dict]:
        rows = self._store[self._name]
        out = []
        for row in rows:
            if self._matches(row):
                out.append(row)
        if self._order:
            col, desc = self._order
            out.sort(key=lambda r: r.get(col) or "", reverse=desc)
        if self._limit is not None:
            out = out[: self._limit]
        return out

    def _matches(self, row: dict) -> bool:
        for op, col, val in self._filters:
            cell = row.get(col)
            if op == "eq" and cell != val:
                return False
            if op == "gte" and not (cell is not None and cell >= val):
                return False
            if op == "gt" and not (cell is not None and cell > val):
                return False
            if op == "is" and val == "null" and cell is not None:
                return False
            if op == "in" and cell not in val:
                return False
        return True

    def execute(self) -> MemoryResponse:
        if self._mutation:
            return self._run_mutation()
        rows = self._filtered()
        if self._count_exact:
            return MemoryResponse(data=[], count=len(rows))
        return MemoryResponse(data=copy.deepcopy(rows), count=len(rows))

    def _run_mutation(self) -> MemoryResponse:
        op = self._mutation["op"]
        if op == "upsert":
            row = copy.deepcopy(self._mutation["row"])
            key = (self._mutation.get("on_conflict") or "event_id").split(",")[0].strip()
            idx = next(
                (i for i, r in enumerate(self._store[self._name]) if r.get(key) == row.get(key)),
                None,
            )
            if idx is not None:
                self._store[self._name][idx] = {**self._store[self._name][idx], **row}
            else:
                self._store[self._name].append(row)
            return MemoryResponse(data=[row])
        if op == "insert":
            row = copy.deepcopy(self._mutation["row"])
            self._store[self._name].append(row)
            return MemoryResponse(data=[row])
        if op == "update":
            patch = self._mutation["row"]
            for row in self._store[self._name]:
                if self._matches(row):
                    row.update(patch)
            return MemoryResponse(data=[])
        if op == "delete":
            self._store[self._name] = [r for r in self._store[self._name] if not self._matches(r)]
            return MemoryResponse(data=[])
        return MemoryResponse(data=[])
