import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Optional
import aiosqlite

DEFAULT_DB_PATH = str(Path(__file__).resolve().parent.parent.parent / "sd_interview.db")
SCHEMA_VERSION = 1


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


@asynccontextmanager
async def get_db_connection(db_path: Optional[str] = None) -> AsyncIterator[aiosqlite.Connection]:
    """
    Opens an aiosqlite connection with production-hardened per-connection PRAGMAs:
    - foreign_keys = ON (enforces ON DELETE CASCADE on every connection)
    - busy_timeout = 10000 (retries up to 10s on SQLITE_BUSY write contention)
    - synchronous = NORMAL (safe in WAL mode, avoids fsync on every commit)
    - temp_store = MEMORY (faster sorts/temp tables)
    """
    path = get_db_path(db_path)
    async with aiosqlite.connect(path, timeout=10.0) as db:
        await db.execute("PRAGMA foreign_keys = ON;")
        await db.execute("PRAGMA busy_timeout = 10000;")
        await db.execute("PRAGMA synchronous = NORMAL;")
        await db.execute("PRAGMA temp_store = MEMORY;")
        yield db


async def checkpoint_wal(db_path: Optional[str] = None) -> None:
    """Truncates the SQLite WAL file back into the main database file."""
    path = get_db_path(db_path)
    if not os.path.exists(path):
        return
    async with get_db_connection(path) as db:
        await db.execute("PRAGMA wal_checkpoint(TRUNCATE);")


async def init_db(db_path: Optional[str] = None) -> None:
    path = get_db_path(db_path)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)

    async with get_db_connection(path) as db:
        await db.execute("PRAGMA journal_mode = WAL;")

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

        # Secondary indexes to eliminate full table scans on list/detail queries
        await db.execute("CREATE INDEX IF NOT EXISTS idx_sessions_created_at ON sessions(created_at DESC);")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_turns_session_id ON turns(session_id, id);")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_code_snapshots_session_id ON code_snapshots(session_id, id);")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_diagram_snapshots_session_id ON diagram_snapshots(session_id, id);")

        await db.execute(f"PRAGMA user_version = {SCHEMA_VERSION};")
        await db.commit()
