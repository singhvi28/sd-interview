import os
from pathlib import Path
from typing import Optional
import aiosqlite

DEFAULT_DB_PATH = str(Path(__file__).resolve().parent.parent.parent / "sd_interview.db")


def get_db_path(override_path: Optional[str] = None) -> str:
    if override_path:
        return override_path
    env_path = os.getenv("SQLITE_DB_PATH")
    if env_path:
        return env_path
    # Vercel Functions only allow writes under /tmp
    if os.getenv("VERCEL"):
        return "/tmp/sd_interview.db"
    return DEFAULT_DB_PATH


async def init_db(db_path: Optional[str] = None) -> None:
    path = get_db_path(db_path)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)

    async with aiosqlite.connect(path) as db:
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA foreign_keys=ON;")

        await db.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            track TEXT NOT NULL,
            problem_id TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        );
        """)

        await db.execute("""
        CREATE TABLE IF NOT EXISTS turns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            text TEXT NOT NULL,
            timestamp REAL NOT NULL,
            metadata_json TEXT DEFAULT '{}',
            created_at REAL NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        """)

        await db.execute("""
        CREATE TABLE IF NOT EXISTS code_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            files_json TEXT NOT NULL,
            entry_file TEXT NOT NULL,
            created_at REAL NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        """)

        await db.execute("""
        CREATE TABLE IF NOT EXISTS diagram_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            elements_json TEXT DEFAULT '[]',
            summary TEXT DEFAULT '',
            image_png BLOB,
            created_at REAL NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        """)

        await db.execute("""
        CREATE TABLE IF NOT EXISTS evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT UNIQUE NOT NULL,
            verdict TEXT DEFAULT '',
            score REAL DEFAULT 0.0,
            report_markdown TEXT NOT NULL,
            metrics_json TEXT DEFAULT '{}',
            created_at REAL NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        """)

        await db.commit()
