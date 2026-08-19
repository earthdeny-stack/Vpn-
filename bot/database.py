import aiosqlite
import asyncio
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import json

from .config import DB_PATH

CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    full_name TEXT,
    is_trusted INTEGER DEFAULT 0,
    trusted_code TEXT,
    is_authed_password INTEGER DEFAULT 0,
    created_at TEXT,
    last_active TEXT
);

CREATE TABLE IF NOT EXISTS trusted_links (
    code TEXT PRIMARY KEY,
    created_by INTEGER,
    created_at TEXT,
    usage_count INTEGER DEFAULT 0,
    max_uses INTEGER DEFAULT 0,
    is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS vpn_keys (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    source_link TEXT,
    subscription_link TEXT,
    config_data TEXT,
    status TEXT DEFAULT 'active',
    created_at TEXT,
    expires_at TEXT,
    is_favorite_origin INTEGER DEFAULT 0,
    favorite_id INTEGER,
    FOREIGN KEY(user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS favorite_vpns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT,
    display_name TEXT,
    message_id INTEGER,
    channel_message_id INTEGER,
    is_used INTEGER DEFAULT 0,
    used_by INTEGER,
    used_by_username TEXT,
    used_at TEXT,
    added_by INTEGER,
    created_at TEXT,
    original_text TEXT
);

CREATE TABLE IF NOT EXISTS stats_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT,
    user_id INTEGER,
    meta TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(CREATE_TABLES)
        await db.commit()
        # Seed some favorite VPNs if empty
        async with db.execute("SELECT COUNT(*) FROM favorite_vpns") as cur:
            count = (await cur.fetchone())[0]
        if count == 0:
            now = datetime.utcnow().isoformat()
            seed = [
                ("@ProtonVPN_Trial", "Proton VPN Trial", "🔐 Proton VPN — 7 дней Premium", now),
                ("@NordVPNFree", "Nord VPN Free", "🛡️ NordVPN Trial — 3 дня", now),
                ("https://windscribe.com/trial", "Windscribe", "🌬️ Windscribe — 10GB trial", now),
                ("@OutlineTrial_Bot", "Outline Trial", "📦 Outline Trial Access", now),
            ]
            for source, name, orig, ts in seed:
                await db.execute(
                    "INSERT INTO favorite_vpns (source, display_name, original_text, created_at) VALUES (?, ?, ?, ?)",
                    (source, name, orig, ts)
                )
            await db.commit()

async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cur:
            return await cur.fetchone()

async def upsert_user(user_id: int, username: str, full_name: str):
    now = datetime.utcnow().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,)) as cur:
            exists = await cur.fetchone()
        if exists:
            await db.execute(
                "UPDATE users SET username=?, full_name=?, last_active=? WHERE user_id=?",
                (username, full_name, now, user_id)
            )
        else:
            await db.execute(
                "INSERT INTO users (user_id, username, full_name, created_at, last_active) VALUES (?, ?, ?, ?, ?)",
                (user_id, username, full_name, now, now)
            )
        await db.commit()

async def set_user_trusted(user_id: int, code: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET is_trusted=1, trusted_code=? WHERE user_id=?", (code, user_id))
        await db.commit()

async def set_user_authed_password(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET is_authed_password=1 WHERE user_id=?", (user_id,))
        await db.commit()

async def is_authorized(user_id: int) -> bool:
    row = await get_user(user_id)
    if not row:
        return False
    return bool(row["is_trusted"] or row["is_authed_password"])

async def add_trusted_link(code: str, created_by: int, max_uses: int = 0):
    now = datetime.utcnow().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO trusted_links (code, created_by, created_at, max_uses, is_active) VALUES (?, ?, ?, ?, 1)",
            (code, created_by, now, max_uses)
        )
        await db.commit()

async def get_trusted_link(code: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM trusted_links WHERE code=? AND is_active=1", (code,)) as cur:
            return await cur.fetchone()

async def use_trusted_link(code: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE trusted_links SET usage_count = usage_count + 1 WHERE code=?", (code,))
        await db.commit()

async def delete_trusted_link(code: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE trusted_links SET is_active=0 WHERE code=?", (code,))
        await db.commit()

async def list_trusted_links():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM trusted_links WHERE is_active=1 ORDER BY created_at DESC") as cur:
            return await cur.fetchall()

async def add_vpn_key(user_id: int, source_link: str, subscription_link: str, config_data: dict, ttl_days: int = 7, favorite_id: Optional[int] = None):
    now = datetime.utcnow()
    expires = now + timedelta(days=ttl_days)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO vpn_keys (user_id, source_link, subscription_link, config_data, created_at, expires_at, favorite_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, source_link, subscription_link, json.dumps(config_data, ensure_ascii=False), now.isoformat(), expires.isoformat(), favorite_id)
        )
        await db.commit()
        return expires

async def get_user_keys(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM vpn_keys WHERE user_id=? ORDER BY created_at DESC", (user_id,)) as cur:
            return await cur.fetchall()

async def revoke_key(key_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE vpn_keys SET status='revoked' WHERE id=?", (key_id,))
        await db.commit()

async def list_active_keys():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM vpn_keys WHERE status='active' ORDER BY created_at DESC LIMIT 100") as cur:
            return await cur.fetchall()

# Favorite VPNs
async def list_favorites(only_unused=True):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if only_unused:
            q = "SELECT * FROM favorite_vpns WHERE is_used=0 ORDER BY created_at ASC"
        else:
            q = "SELECT * FROM favorite_vpns ORDER BY created_at DESC"
        async with db.execute(q) as cur:
            return await cur.fetchall()

async def get_favorite_by_id(fav_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM favorite_vpns WHERE id=?", (fav_id,)) as cur:
            return await cur.fetchone()

async def mark_favorite_used(fav_id: int, used_by: int, used_by_username: str, channel_message_id: Optional[int] = None):
    now = datetime.utcnow().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE favorite_vpns SET is_used=1, used_by=?, used_by_username=?, used_at=? WHERE id=?",
            (used_by, used_by_username, now, fav_id)
        )
        await db.commit()

async def add_favorite_vpn(source: str, display_name: str, original_text: str, added_by: int, channel_message_id: Optional[int] = None):
    now = datetime.utcnow().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "INSERT INTO favorite_vpns (source, display_name, original_text, added_by, created_at, channel_message_id) VALUES (?, ?, ?, ?, ?, ?)",
            (source, display_name, original_text, added_by, now, channel_message_id)
        )
        await db.commit()
        return cur.lastrowid

# Stats
async def add_stats_event(type_: str, user_id: Optional[int] = None, meta: Optional[dict] = None):
    now = datetime.utcnow().isoformat()
    meta_s = json.dumps(meta, ensure_ascii=False) if meta else None
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO stats_events (type, user_id, meta, created_at) VALUES (?, ?, ?, ?)",
            (type_, user_id, meta_s, now)
        )
        await db.commit()

async def get_stats(days=7):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        since = (datetime.utcnow() - timedelta(days=days)).isoformat()
        async with db.execute("""
            SELECT type, DATE(created_at) as d, COUNT(*) as cnt
            FROM stats_events
            WHERE created_at >= ?
            GROUP BY type, DATE(created_at)
            ORDER BY d ASC
        """, (since,)) as cur:
            rows = await cur.fetchall()
        # Users influx
        async with db.execute("""
            SELECT DATE(created_at) as d, COUNT(*) as cnt FROM users
            WHERE created_at >= ?
            GROUP BY DATE(created_at)
        """, (since,)) as cur:
            users = await cur.fetchall()
        return {"events": rows, "users": users}

async def get_counts():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM users") as cur:
            users_total = (await cur.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM vpn_keys WHERE status='active'") as cur:
            active_keys = (await cur.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM stats_events WHERE type='success'") as cur:
            succ = (await cur.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM stats_events WHERE type='error'") as cur:
            err = (await cur.fetchone())[0]
        return users_total, active_keys, succ, err
