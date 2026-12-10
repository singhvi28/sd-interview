import json
import time
from typing import Any, Dict, List, Optional
import aiosqlite
from .database import get_db_path, get_db_connection
from .models import SessionRecord, TurnRecord


class SessionRepository:
    """
    CRUD repository for sessions, conversational turns, code snapshots, and evaluations.
    """

    def __init__(self, db_path: Optional[str] = None):
        self._explicit_db_path = db_path

    @property
    def db_path(self) -> str:
        return get_db_path(self._explicit_db_path)

    async def create_or_update_session(self, session: SessionRecord) -> None:
        async with get_db_connection(self.db_path) as db:
            await db.execute("""
            INSERT INTO sessions (id, track, problem_id, difficulty, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                updated_at = excluded.updated_at;
            """, (
                session.id,
                session.track,
                session.problem_id,
                session.difficulty,
                session.status,
                session.created_at,
                session.updated_at
            ))
            await db.commit()

    async def get_session(self, session_id: str) -> Optional[SessionRecord]:
        async with get_db_connection(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM sessions WHERE id = ?", (session_id,))
            row = await cursor.fetchone()
            if not row:
                return None
            return SessionRecord(
                id=row["id"],
                track=row["track"],
                problem_id=row["problem_id"],
                difficulty=row["difficulty"],
                status=row["status"],
                created_at=row["created_at"],
                updated_at=row["updated_at"]
            )

    async def list_sessions(self, limit: int = 50) -> List[SessionRecord]:
        async with get_db_connection(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM sessions ORDER BY created_at DESC LIMIT ?",
                (limit,)
            )
            rows = await cursor.fetchall()
            return [
                SessionRecord(
                    id=r["id"],
                    track=r["track"],
                    problem_id=r["problem_id"],
                    difficulty=r["difficulty"],
                    status=r["status"],
                    created_at=r["created_at"],
                    updated_at=r["updated_at"]
                )
                for r in rows
            ]

    async def delete_session(self, session_id: str) -> bool:
        async with get_db_connection(self.db_path) as db:
            cursor = await db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            await db.commit()
            return (cursor.rowcount or 0) > 0

    async def add_turn(self, turn: TurnRecord) -> int:
        async with get_db_connection(self.db_path) as db:
            cursor = await db.execute("""
            INSERT INTO turns (session_id, role, text, timestamp, metadata_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?);
            """, (
                turn.session_id,
                turn.role,
                turn.text,
                turn.timestamp,
                json.dumps(turn.metadata),
                turn.created_at
            ))
            await db.commit()
            return cursor.lastrowid

    async def get_turns(self, session_id: str) -> List[TurnRecord]:
        async with get_db_connection(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM turns WHERE session_id = ? ORDER BY id ASC",
                (session_id,)
            )
            rows = await cursor.fetchall()
            return [
                TurnRecord(
                    id=r["id"],
                    session_id=r["session_id"],
                    role=r["role"],
                    text=r["text"],
                    timestamp=r["timestamp"],
                    metadata=json.loads(r["metadata_json"] or "{}"),
                    created_at=r["created_at"]
                )
                for r in rows
            ]

    async def save_code_snapshot(
        self,
        session_id: str,
        files: Dict[str, str],
        entry_file: str = "solution.py"
    ) -> int:
        async with get_db_connection(self.db_path) as db:
            cursor = await db.execute("""
            INSERT INTO code_snapshots (session_id, files_json, entry_file, created_at)
            VALUES (?, ?, ?, ?);
            """, (session_id, json.dumps(files), entry_file, time.time()))
            await db.commit()
            return cursor.lastrowid

    async def save_diagram_snapshot(
        self,
        session_id: str,
        elements: Any,
        summary: str = "",
        image_png: Optional[bytes] = None,
        max_per_session: int = 3
    ) -> int:
        async with get_db_connection(self.db_path) as db:
            # Skip duplicate consecutive PNG snapshot writes to avoid BLOB bloat
            if image_png is not None:
                cur = await db.execute(
                    "SELECT id, image_png, summary FROM diagram_snapshots WHERE session_id = ? ORDER BY id DESC LIMIT 1",
                    (session_id,)
                )
                latest = await cur.fetchone()
                if latest and latest[1] == image_png and (latest[2] or "") == (summary or ""):
                    return latest[0]

            cursor = await db.execute("""
            INSERT INTO diagram_snapshots (session_id, elements_json, summary, image_png, created_at)
            VALUES (?, ?, ?, ?, ?);
            """, (session_id, json.dumps(elements), summary, image_png, time.time()))
            new_id = cursor.lastrowid

            # Retain only the latest `max_per_session` snapshots per session
            if max_per_session > 0:
                await db.execute("""
                DELETE FROM diagram_snapshots
                WHERE session_id = ?
                  AND id NOT IN (
                      SELECT id FROM diagram_snapshots
                      WHERE session_id = ?
                      ORDER BY id DESC
                      LIMIT ?
                  );
                """, (session_id, session_id, max_per_session))

            await db.commit()
            return new_id

    async def save_evaluation(
        self,
        session_id: str,
        report_markdown: str,
        metrics: Dict[str, Any],
        verdict: str = "",
        score: float = 0.0
    ) -> None:
        async with get_db_connection(self.db_path) as db:
            await db.execute("""
            INSERT INTO evaluations (session_id, verdict, score, report_markdown, metrics_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                verdict = excluded.verdict,
                score = excluded.score,
                report_markdown = excluded.report_markdown,
                metrics_json = excluded.metrics_json;
            """, (session_id, verdict, score, report_markdown, json.dumps(metrics), time.time()))
            await db.execute("""
            UPDATE sessions SET status = 'completed', updated_at = ? WHERE id = ?;
            """, (time.time(), session_id))
            await db.commit()

    async def get_evaluation(self, session_id: str) -> Optional[Dict[str, Any]]:
        async with get_db_connection(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM evaluations WHERE session_id = ?", (session_id,))
            row = await cursor.fetchone()
            if not row:
                return None
            return {
                "session_id": row["session_id"],
                "verdict": row["verdict"],
                "score": row["score"],
                "report_markdown": row["report_markdown"],
                "metrics": json.loads(row["metrics_json"] or "{}"),
                "created_at": row["created_at"]
            }
