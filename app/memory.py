"""Persistent self-training memory and knowledge store (SQLite).

Stores important facts, user preferences, and auto-learned takeaways
from completed runs so every future task automatically consults them.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'knowledge',
            tags TEXT NOT NULL DEFAULT '',
            agents_json TEXT NOT NULL DEFAULT '[]',
            hits INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )
    return conn


def add_memory(
    db_path: Path,
    title: str,
    content: str,
    category: str = "knowledge",
    tags: str = "",
    agents: list[str] | None = None,
) -> dict:
    """Save a knowledge item, preference, or self-trained pattern."""
    now = datetime.now(timezone.utc).isoformat()
    clean_title = (title or "Saved note").strip()[:160]
    clean_content = (content or "").strip()[:8000]
    if not clean_content:
        raise ValueError("Memory content cannot be empty.")
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO memories (title, content, category, tags, agents_json, hits, created_at)
            VALUES (?, ?, ?, ?, ?, 0, ?)
            """,
            (clean_title, clean_content, category, tags.strip()[:200], json.dumps(agents or []), now),
        )
        row_id = int(cur.lastrowid)
    return {
        "id": row_id,
        "title": clean_title,
        "content": clean_content,
        "category": category,
        "tags": tags.strip()[:200],
        "agents": agents or [],
        "hits": 0,
        "created_at": now,
    }


def list_memories(db_path: Path, limit: int = 50) -> list[dict]:
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM memories ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "content": r["content"],
            "category": r["category"],
            "tags": r["tags"],
            "agents": json.loads(r["agents_json"] or "[]"),
            "hits": r["hits"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def delete_memory(db_path: Path, memory_id: int) -> bool:
    with _connect(db_path) as conn:
        cur = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return cur.rowcount > 0


def search_memories(db_path: Path, query: str, limit: int = 3) -> list[dict]:
    """Retrieve the most relevant saved or self-trained memories for a task."""
    words = {
        w for w in re.findall(r"[a-z0-9]{3,}", (query or "").lower())
        if w not in {"the", "and", "for", "with", "that", "this", "from", "our", "your"}
    }
    items = list_memories(db_path, limit=120)
    scored: list[tuple[int, dict]] = []
    for item in items:
        hay = (item["title"] + " " + item["content"] + " " + item["tags"]).lower()
        overlap = sum(2 if w in item["title"].lower() else 1 for w in words if w in hay)
        if item["category"] == "self_trained":
            overlap += 1
        if overlap > 0 or not words:
            scored.append((overlap, item))
    scored.sort(key=lambda x: (x[0], x[1]["id"]), reverse=True)
    top = [item for _, item in scored[:limit]]
    if top:
        with _connect(db_path) as conn:
            conn.executemany(
                "UPDATE memories SET hits = hits + 1 WHERE id = ?",
                [(m["id"],) for m in top],
            )
    return top


def auto_learn_from_run(
    db_path: Path,
    task: str,
    final_result: str,
    agents: list[str] | None = None,
) -> dict | None:
    """Extract a concise reusable takeaway from a completed run."""
    clean = " ".join((final_result or "").split())
    if len(clean) < 40:
        return None
    snippet = clean[:600]
    title = f"Auto-learned: {task.strip()[:80]}"
    return add_memory(
        db_path,
        title=title,
        content=snippet,
        category="self_trained",
        tags="auto-learned",
        agents=agents or [],
    )


def train_from_file(db_path: Path, filename: str, data: bytes) -> dict:
    """Extract text from an uploaded file and self-train persistent memory."""
    from .documents import extract_text

    extracted = extract_text(filename, data)
    if not extracted.get("readable") or not extracted.get("text"):
        raise ValueError(extracted.get("note") or f"Could not extract readable text from {filename}.")
    text = extracted["text"]
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if len(p.strip()) >= 25]
    if not paragraphs:
        paragraphs = [text[:2000]]
    saved_items = []
    for idx, chunk in enumerate(paragraphs[:8], 1):
        saved_items.append(
            add_memory(
                db_path,
                title=f"File ({filename}) — part {idx}",
                content=chunk[:2000],
                category="file_trained",
                tags=f"file,{filename}",
                agents=["trainer_curator"],
            )
        )
    return {
        "filename": filename,
        "kind": extracted.get("kind", "Document"),
        "stats": extracted.get("stats", {}),
        "chunks_trained": len(saved_items),
        "memories": saved_items,
    }
