"""Orders in SQLite and chat sessions in memory.

Sessions live in memory, so a restart forgets half-finished chats (confirmed
orders are safe in SQLite). For a real client with several servers, sessions
would move to Redis or the database.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections import OrderedDict

from .engine import Session

SESSION_TTL = 2 * 60 * 60  # forget a half-finished chat after 2 idle hours
MAX_SESSIONS = 5000


class Orders:
    def __init__(self, path: str):
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        self._db.execute("""CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
            customer TEXT NOT NULL, name TEXT NOT NULL, address TEXT NOT NULL,
            items TEXT NOT NULL, subtotal INTEGER NOT NULL, delivery INTEGER NOT NULL,
            total INTEGER NOT NULL)""")
        columns = {row[1] for row in self._db.execute("PRAGMA table_info(orders)")}
        if "note" not in columns:  # databases created before special instructions existed
            self._db.execute("ALTER TABLE orders ADD COLUMN note TEXT")
        self._db.commit()

    def add(self, customer: str, order: dict) -> str:
        with self._lock:
            cursor = self._db.execute(
                "INSERT INTO orders (created_at, customer, name, address, items, subtotal, delivery, total, note) "
                "VALUES (datetime('now'), ?, ?, ?, ?, ?, ?, ?, ?)",
                (customer, order["name"], order["address"], json.dumps(order["items"]),
                 order["subtotal"], order["delivery"], order["total"], order.get("note") or None))
            self._db.commit()
            return f"SC-{cursor.lastrowid:04d}"

    def recent(self, limit: int = 50) -> list:
        with self._lock:
            rows = self._db.execute(
                "SELECT id, created_at, customer, name, address, items, total, note FROM orders "
                "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"number": f"SC-{r[0]:04d}", "created_at": r[1], "customer": r[2], "name": r[3],
                 "address": r[4], "items": json.loads(r[5]), "total": r[6], "note": r[7]} for r in rows]


class Sessions:
    def __init__(self):
        self._data: OrderedDict = OrderedDict()  # key -> (last_seen, Session)
        self._lock = threading.Lock()

    def get(self, key: str) -> Session:
        now = time.time()
        with self._lock:
            seen, session = self._data.pop(key, (now, None))
            if session is None or now - seen > SESSION_TTL:
                session = Session()
            self._data[key] = (now, session)
            while len(self._data) > MAX_SESSIONS:
                self._data.popitem(last=False)  # drop the least recently active chat
            return session
