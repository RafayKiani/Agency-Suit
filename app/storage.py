"""SQLite run log: plan, approval, execution, cache, duplicate guard.

Status flow: awaiting_approval -> approved ->
completed_awaiting_final_approval. A completed execution for the same
task is reused from cache, so approving the same plan twice never
spends tokens twice.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class RunStore:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        with self._connect() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                task TEXT NOT NULL,
                task_hash TEXT NOT NULL,
                team TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'awaiting_approval',
                result TEXT NOT NULL
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_runs_hash ON runs(task_hash)")
            # v6 multi-task columns, added in place so existing
            # databases keep working after a folder replace.
            cols = {r[1] for r in conn.execute("PRAGMA table_info(runs)")}
            for name, ddl in (
                ("batch_id", "TEXT NOT NULL DEFAULT ''"),
                ("priority", "TEXT NOT NULL DEFAULT 'normal'"),
                ("client", "TEXT NOT NULL DEFAULT ''"),
            ):
                if name not in cols:
                    conn.execute(f"ALTER TABLE runs ADD COLUMN {name} {ddl}")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def task_hash(task: str) -> str:
        return hashlib.sha256(" ".join(task.lower().split()).encode()).hexdigest()

    def seen_before(self, task: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM runs WHERE task_hash = ? LIMIT 1",
                (self.task_hash(task),),
            ).fetchone()
        return row is not None

    def save(
        self,
        task: str,
        team: list[str],
        result: dict,
        batch_id: str = "",
        priority: str = "normal",
        client: str = "",
    ) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO runs (created_at, task, task_hash, team, "
                "result, batch_id, priority, client) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    datetime.now(timezone.utc).isoformat(),
                    task,
                    self.task_hash(task),
                    json.dumps(team),
                    json.dumps(result),
                    batch_id,
                    priority,
                    client,
                ),
            )
            return int(cursor.lastrowid)

    def get_run(self, run_id: int) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            return None
        run = dict(row)
        run["team"] = json.loads(run["team"])
        run["result"] = json.loads(run["result"])
        return run

    def update_run(self, run_id: int, status: str, result: dict) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                "UPDATE runs SET status = ?, result = ? WHERE id = ?",
                (status, json.dumps(result), run_id),
            )
            return cursor.rowcount > 0

    def find_completed(self, task: str, exclude_id: int | None = None) -> dict | None:
        """Latest completed execution of this exact task, for cache reuse."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM runs WHERE task_hash = ? AND status LIKE "
                "'completed%' ORDER BY id DESC LIMIT 5",
                (self.task_hash(task),),
            ).fetchall()
        for row in rows:
            if exclude_id is not None and row["id"] == exclude_id:
                continue
            run = dict(row)
            run["team"] = json.loads(run["team"])
            run["result"] = json.loads(run["result"])
            if run["result"].get("execution", {}).get("steps"):
                return run
        return None

    def history(self, limit: int = 20) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, created_at, task, team, status, batch_id, "
                "priority, client FROM runs "
                "ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) | {"team": json.loads(row["team"])} for row in rows]

    def approve(self, run_id: int) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                "UPDATE runs SET status = 'approved' "
                "WHERE id = ? AND status = 'awaiting_approval'",
                (run_id,),
            )
            if cursor.rowcount:
                return True
            # Already approved/executed: approving again is a no-op,
            # not an error, and must never re-spend tokens.
            row = conn.execute("SELECT 1 FROM runs WHERE id = ?", (run_id,)).fetchone()
            return row is not None


    def queue(self, limit: int = 100) -> list[dict]:
        """Open work first: awaiting approval / needs input, then done."""
        rows = self.history(limit=limit)
        order = {"awaiting_approval": 0, "needs_input": 1, "approved": 2}
        prio = {"high": 0, "normal": 1, "low": 2}
        return sorted(
            rows,
            key=lambda r: (
                order.get(r["status"], 3),
                prio.get(r.get("priority", "normal"), 1),
                -r["id"],
            ),
        )

    def pending_ids(self, batch_id: str = "") -> list[int]:
        """Run ids still waiting for approval, oldest first (run order)."""
        with self._connect() as conn:
            if batch_id:
                rows = conn.execute(
                    "SELECT id FROM runs WHERE status = 'awaiting_approval' "
                    "AND batch_id = ? ORDER BY id",
                    (batch_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id FROM runs WHERE status = 'awaiting_approval' "
                    "ORDER BY id"
                ).fetchall()
        return [int(r[0]) for r in rows]
