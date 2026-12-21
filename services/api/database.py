"""SQLite persistence layer for TurtleEye API.

All user data stays on the operator's local machine. The data directory is
git-ignored and no observation table, image, audio or annotation file is
distributed with this repository.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

FEEDBACK_VALUES = ("correct", "wrong", "unsure")

CONFIDENCE_LABELS = {
    "high": "高置信",
    "medium": "中置信",
    "low": "低置信",
    "demo": "演示模式",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    openid TEXT NOT NULL UNIQUE,
    token_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    object_type TEXT NOT NULL,
    species TEXT NOT NULL,
    confidence REAL NOT NULL,
    confidence_percent INTEGER NOT NULL,
    confidence_level TEXT NOT NULL,
    protection_level TEXT NOT NULL,
    advice TEXT NOT NULL,
    model_version TEXT NOT NULL,
    is_mock INTEGER NOT NULL DEFAULT 0,
    feedback TEXT CHECK (feedback IN ('correct', 'wrong', 'unsure')),
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_records_user_created
    ON records (user_id, id DESC);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def row_to_dict(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    if row is None:
        return None
    return {key: row[key] for key in row.keys()}


def serialize_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """Add display helpers without exposing internal storage details."""
    enriched = dict(record)
    enriched["confidence_label"] = CONFIDENCE_LABELS.get(
        str(record.get("confidence_level", "")), "低置信"
    )
    enriched["is_mock"] = bool(record.get("is_mock", 0))
    return enriched


class Database:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    def upsert_user(self, openid: str, token_hash: str) -> Dict[str, Any]:
        now = utc_now()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM users WHERE openid = ?", (openid,)
            ).fetchone()
            if existing is None:
                conn.execute(
                    "INSERT INTO users (openid, token_hash, created_at) VALUES (?, ?, ?)",
                    (openid, token_hash, now),
                )
            else:
                conn.execute(
                    "UPDATE users SET token_hash = ? WHERE id = ?",
                    (token_hash, existing["id"]),
                )
            row = conn.execute(
                "SELECT id, openid, created_at FROM users WHERE openid = ?",
                (openid,),
            ).fetchone()
        assert row is not None
        return row_to_dict(row)  # type: ignore[return-value]

    def get_user_by_token_hash(self, token_hash: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, openid, created_at FROM users WHERE token_hash = ?",
                (token_hash,),
            ).fetchone()
        return row_to_dict(row)

    def create_record(self, user_id: int, result: Dict[str, Any]) -> Dict[str, Any]:
        now = utc_now()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO records (
                    user_id, object_type, species, confidence, confidence_percent,
                    confidence_level, protection_level, advice, model_version,
                    is_mock, feedback, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
                """,
                (
                    user_id,
                    str(result["object_type"]),
                    str(result["species"]),
                    float(result["confidence"]),
                    int(result["confidence_percent"]),
                    str(result["confidence_level"]),
                    str(result["protection_level"]),
                    str(result["advice"]),
                    str(result["model_version"]),
                    int(bool(result.get("is_mock", False))),
                    now,
                ),
            )
            record_id = int(cursor.lastrowid)
            row = conn.execute(
                "SELECT * FROM records WHERE id = ? AND user_id = ?",
                (record_id, user_id),
            ).fetchone()
        assert row is not None
        return row_to_dict(row)  # type: ignore[return-value]

    def list_records(
        self, user_id: int, limit: int = 50, offset: int = 0
    ) -> Tuple[List[Dict[str, Any]], int]:
        with self._connect() as conn:
            total_row = conn.execute(
                "SELECT COUNT(*) AS total FROM records WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            rows = conn.execute(
                """
                SELECT * FROM records
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ? OFFSET ?
                """,
                (user_id, limit, offset),
            ).fetchall()
        return [row_to_dict(r) for r in rows], int(total_row["total"])  # type: ignore[misc]

    def get_record(self, user_id: int, record_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM records WHERE id = ? AND user_id = ?",
                (record_id, user_id),
            ).fetchone()
        return row_to_dict(row)

    def set_feedback(self, user_id: int, record_id: int, feedback: str) -> bool:
        if feedback not in FEEDBACK_VALUES:
            raise ValueError("unsupported feedback value")
        with self._connect() as conn:
            cursor = conn.execute(
                "UPDATE records SET feedback = ? WHERE id = ? AND user_id = ?",
                (feedback, record_id, user_id),
            )
            return cursor.rowcount > 0

    def get_stats(self, user_id: int) -> Dict[str, int]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN feedback = 'correct' THEN 1 ELSE 0 END) AS correct,
                    SUM(CASE WHEN feedback = 'wrong' THEN 1 ELSE 0 END) AS wrong,
                    SUM(CASE WHEN feedback = 'unsure' THEN 1 ELSE 0 END) AS unsure
                FROM records WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
        return {
            "total": int(row["total"] or 0),
            "correct": int(row["correct"] or 0),
            "wrong": int(row["wrong"] or 0),
            "unsure": int(row["unsure"] or 0),
        }
