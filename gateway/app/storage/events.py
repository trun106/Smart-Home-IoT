"""Bounded SQLite log with UTC event timestamps."""

import json
import sqlite3

from app.schemas import utc_now


class EventStore:
    def __init__(self, path):
        self.connection = sqlite3.connect(path)
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, "
            "timestamp TEXT NOT NULL, kind TEXT NOT NULL, room TEXT NOT NULL, data TEXT NOT NULL)"
        )

    def __call__(self, kind, room, data):
        with self.connection:
            self.connection.execute(
                "INSERT INTO events(timestamp,kind,room,data) VALUES (?,?,?,?)",
                (utc_now().isoformat(), kind, room, json.dumps(data)),
            )
            self.connection.execute("DELETE FROM events WHERE id <= (SELECT max(id)-50000 FROM events)")

    def recent(self, limit, kind=None):
        where = "WHERE kind = ?" if kind else ""
        args = (kind, limit) if kind else (limit,)
        rows = self.connection.execute(
            f"SELECT id,timestamp,kind,room,data FROM events {where} ORDER BY id DESC LIMIT ?", args
        )
        return [
            {"id": ident, "timestamp": ts, "kind": event, "room": room, "data": json.loads(data)}
            for ident, ts, event, room, data in rows
        ]

    def close(self):
        self.connection.close()
