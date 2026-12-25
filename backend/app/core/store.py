"""Saves runs and their events in SQLite.

Each run is a list of events that only ever grows. The live screen, a page
refresh and an old report all read the same list, so they can never disagree.
"""

import json
import sqlite3
import time
from pathlib import Path


class Store:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.executescript(
            """
            PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, input TEXT NOT NULL,
                status TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS events (
                run_id TEXT NOT NULL REFERENCES runs(id), seq INTEGER NOT NULL,
                type TEXT NOT NULL, data TEXT NOT NULL, PRIMARY KEY (run_id, seq));
            """
        )

    def create(self, run_id: str, kind: str, given: dict) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?)", (run_id, kind, json.dumps(given), "queued", time.time())
            )

    def set_status(self, run_id: str, status: str) -> None:
        with self._db:
            self._db.execute("UPDATE runs SET status = ? WHERE id = ?", (status, run_id))

    def add_event(self, run_id: str, type_: str, data: dict) -> dict:
        with self._db:
            seq = self._db.execute(
                "SELECT COALESCE(MAX(seq), 0) + 1 FROM events WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
            self._db.execute(
                "INSERT INTO events VALUES (?,?,?,?)", (run_id, seq, type_, json.dumps(data, ensure_ascii=False))
            )
        return {"seq": seq, "type": type_, "data": data}

    def get(self, run_id: str) -> dict | None:
        row = self._db.execute("SELECT id, kind, input, status, created FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not row:
            return None
        return {"id": row[0], "kind": row[1], "input": json.loads(row[2]), "status": row[3], "created": row[4]}

    def events(self, run_id: str, after: int = 0) -> list[dict]:
        rows = self._db.execute(
            "SELECT seq, type, data FROM events WHERE run_id = ? AND seq > ? ORDER BY seq", (run_id, after)
        )
        return [{"seq": s, "type": t, "data": json.loads(d)} for s, t, d in rows]

    def unfinished(self) -> list[str]:
        return [r[0] for r in self._db.execute("SELECT id FROM runs WHERE status IN ('queued','running')")]
