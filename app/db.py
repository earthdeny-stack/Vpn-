from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import aiosqlite

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT,
    full_name TEXT NOT NULL,
    authorized INTEGER NOT NULL DEFAULT 0,
    joined_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS invite_codes (
    code TEXT PRIMARY KEY,
    active INTEGER NOT NULL DEFAULT 1,
    created_by INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    use_count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    submitter_user_id INTEGER,
    kind TEXT NOT NULL,
    value TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'available',
    claimed_by INTEGER,
    favorites_message_id INTEGER,
    created_at TEXT NOT NULL,
    claimed_at TEXT,
    FOREIGN KEY(submitter_user_id) REFERENCES users(id),
    FOREIGN KEY(claimed_by) REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS trials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    source_id INTEGER NOT NULL,
    subscription_url TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    started_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    closed_at TEXT,
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(source_id) REFERENCES sources(id)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    event_type TEXT NOT NULL,
    detail TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sources_status ON sources(status);
CREATE INDEX IF NOT EXISTS idx_trials_user ON trials(user_id);
CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at);
"""


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


class Database:
    def __init__(self, path: Path):
        self.path = path

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[aiosqlite.Connection]:
        db = await aiosqlite.connect(self.path)
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys=ON")
        try:
            yield db
        finally:
            await db.close()

    async def init(self, admin_id: int) -> None:
        async with self.connect() as db:
            await db.executescript(SCHEMA)
            await db.execute(
                "INSERT OR IGNORE INTO invite_codes(code, created_by, created_at) VALUES(?, ?, ?)",
                ("Admin1", admin_id, now_iso()),
            )
            await db.commit()

    async def upsert_user(self, user_id: int, username: str | None, full_name: str) -> bool:
        now = now_iso()
        async with self.connect() as db:
            old = await (await db.execute("SELECT id FROM users WHERE id=?", (user_id,))).fetchone()
            await db.execute(
                """INSERT INTO users(id, username, full_name, joined_at, last_seen_at)
                   VALUES(?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET username=excluded.username,
                   full_name=excluded.full_name, last_seen_at=excluded.last_seen_at""",
                (user_id, username, full_name, now, now),
            )
            await db.commit()
            return old is None

    async def authorize(self, user_id: int) -> None:
        async with self.connect() as db:
            await db.execute("UPDATE users SET authorized=1 WHERE id=?", (user_id,))
            await db.commit()

    async def is_authorized(self, user_id: int) -> bool:
        async with self.connect() as db:
            row = await (await db.execute("SELECT authorized FROM users WHERE id=?", (user_id,))).fetchone()
            return bool(row and row["authorized"])

    async def consume_invite(self, code: str) -> bool:
        async with self.connect() as db:
            cur = await db.execute(
                "UPDATE invite_codes SET use_count=use_count+1 WHERE code=? AND active=1", (code,)
            )
            await db.commit()
            return cur.rowcount == 1

    async def create_invite(self, code: str, admin_id: int) -> None:
        async with self.connect() as db:
            await db.execute(
                "INSERT INTO invite_codes(code, created_by, created_at) VALUES(?, ?, ?)",
                (code, admin_id, now_iso()),
            )
            await db.commit()

    async def list_invites(self) -> list[dict[str, Any]]:
        async with self.connect() as db:
            rows = await (await db.execute(
                "SELECT code, use_count, created_at FROM invite_codes WHERE active=1 ORDER BY created_at DESC"
            )).fetchall()
            return [dict(r) for r in rows]

    async def disable_invite(self, code: str) -> bool:
        async with self.connect() as db:
            cur = await db.execute("UPDATE invite_codes SET active=0 WHERE code=? AND active=1", (code,))
            await db.commit()
            return cur.rowcount == 1

    async def add_source(self, submitter: int | None, kind: str, value: str) -> int:
        async with self.connect() as db:
            cur = await db.execute(
                "INSERT INTO sources(submitter_user_id, kind, value, created_at) VALUES(?, ?, ?, ?)",
                (submitter, kind, value, now_iso()),
            )
            await db.commit()
            return int(cur.lastrowid)

    async def set_favorites_message(self, source_id: int, message_id: int) -> None:
        async with self.connect() as db:
            await db.execute(
                "UPDATE sources SET favorites_message_id=? WHERE id=?", (message_id, source_id)
            )
            await db.commit()

    async def available_sources(self, limit: int = 20) -> list[dict[str, Any]]:
        async with self.connect() as db:
            rows = await (await db.execute(
                "SELECT id, kind, value FROM sources WHERE status='available' ORDER BY created_at LIMIT ?",
                (limit,),
            )).fetchall()
            return [dict(r) for r in rows]

    async def claim_source(
        self, source_id: int, user_id: int, duration_hours: int
    ) -> tuple[dict[str, Any] | None, int | None]:
        """Atomically claim one source and create its trial."""
        async with self.connect() as db:
            await db.execute("BEGIN IMMEDIATE")
            source = await (await db.execute(
                "SELECT * FROM sources WHERE id=? AND status='available'", (source_id,)
            )).fetchone()
            if not source:
                await db.rollback()
                return None, None
            now = datetime.now(UTC)
            cur = await db.execute(
                """UPDATE sources SET status='claimed', claimed_by=?, claimed_at=?
                   WHERE id=? AND status='available'""",
                (user_id, now.isoformat(), source_id),
            )
            if cur.rowcount != 1:
                await db.rollback()
                return None, None
            expires = now + timedelta(hours=duration_hours)
            trial_cur = await db.execute(
                """INSERT INTO trials(user_id, source_id, subscription_url, started_at, expires_at)
                   VALUES(?, ?, ?, ?, ?)""",
                (user_id, source_id, source["value"], now.isoformat(), expires.isoformat()),
            )
            await db.execute(
                "INSERT INTO events(user_id, event_type, detail, created_at) VALUES(?, 'success', ?, ?)",
                (user_id, f"source:{source_id}", now.isoformat()),
            )
            await db.commit()
            return dict(source), int(trial_cur.lastrowid)

    async def user_trials(self, user_id: int) -> list[dict[str, Any]]:
        async with self.connect() as db:
            rows = await (await db.execute(
                """SELECT t.id, t.status, t.started_at, t.expires_at, s.value
                   FROM trials t JOIN sources s ON s.id=t.source_id
                   WHERE t.user_id=? ORDER BY t.started_at DESC LIMIT 15""",
                (user_id,),
            )).fetchall()
            return [dict(r) for r in rows]

    async def close_trial(self, trial_id: int) -> bool:
        async with self.connect() as db:
            cur = await db.execute(
                "UPDATE trials SET status='closed', closed_at=? WHERE id=? AND status='active'",
                (now_iso(), trial_id),
            )
            await db.commit()
            return cur.rowcount == 1

    async def event(self, event_type: str, user_id: int | None = None, detail: str | None = None) -> None:
        async with self.connect() as db:
            await db.execute(
                "INSERT INTO events(user_id, event_type, detail, created_at) VALUES(?, ?, ?, ?)",
                (user_id, event_type, detail, now_iso()),
            )
            await db.commit()

    async def metrics(self, days: int = 14) -> list[dict[str, Any]]:
        since = (datetime.now(UTC) - timedelta(days=days - 1)).date().isoformat()
        async with self.connect() as db:
            rows = await (await db.execute(
                """SELECT substr(created_at, 1, 10) AS day,
                   SUM(event_type='join') AS joins,
                   SUM(event_type='success') AS successes,
                   SUM(event_type='error') AS errors
                   FROM events WHERE created_at >= ? GROUP BY day ORDER BY day""",
                (since,),
            )).fetchall()
            return [dict(r) for r in rows]

    async def totals(self) -> dict[str, int]:
        async with self.connect() as db:
            users = (await (await db.execute("SELECT COUNT(*) n FROM users")).fetchone())["n"]
            available = (await (await db.execute(
                "SELECT COUNT(*) n FROM sources WHERE status='available'"
            )).fetchone())["n"]
            active = (await (await db.execute(
                "SELECT COUNT(*) n FROM trials WHERE status='active' AND expires_at > ?", (now_iso(),)
            )).fetchone())["n"]
            return {"users": users, "available": available, "active": active}
