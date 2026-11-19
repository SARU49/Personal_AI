"""Local SQLite conversation history and personal facts, with portable backups."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class Memory:
    """Own a versioned SQLite database; never silently upgrade an unknown schema."""

    def __init__(self, path: Path):
        self.path = path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        try:
            version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                existing = self.db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                ).fetchall()
                if existing:
                    raise ValueError("Unversioned database contains tables; refusing to modify it")
                with self.db:
                    self.db.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
                    self.db.execute("CREATE TABLE facts (id INTEGER PRIMARY KEY, content TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
                    self.db.execute("PRAGMA user_version = 1")
            elif version != 1:
                raise ValueError(f"Unsupported memory schema version {version}")
        except Exception:
            self.db.close()
            raise

    def close(self) -> None:
        """Close the database connection."""
        self.db.close()

    def save_turn(self, user: str, assistant: str) -> None:
        """Atomically save a completed exchange."""
        with self.db:
            self.db.executemany("INSERT INTO messages(role, content) VALUES (?, ?)",
                                [("user", user), ("assistant", assistant)])

    def save_facts(self, facts: list[str]) -> None:
        """Save distinct extracted facts in chronological order."""
        with self.db:
            for fact in facts:
                self.db.execute("DELETE FROM facts WHERE content = ?", (fact,))
                self.db.execute("INSERT INTO facts(content) VALUES (?)", (fact,))

    def history(self, limit: int) -> list[dict[str, str]]:
        """Return the most recent completed exchanges in chronological order."""
        rows = self.db.execute("SELECT role, content FROM messages ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"role": role, "content": content} for role, content in reversed(rows)]

    def facts(self, limit: int) -> list[str]:
        """Return the latest facts in chronological order."""
        rows = self.db.execute("SELECT content FROM facts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [row[0] for row in reversed(rows)]

    def export(self, destination: Path) -> None:
        """Export all memory as UTF-8 JSON without replacing existing files."""
        data: dict[str, Any] = {"schema_version": 1}
        for table in ("messages", "facts"):
            cursor = self.db.execute(f"SELECT * FROM {table} ORDER BY id")
            names = [column[0] for column in cursor.description]
            data[table] = [dict(zip(names, row)) for row in cursor]
        with destination.open("x", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.write("\n")

    def backup(self, destination: Path) -> None:
        """Create a consistent SQLite backup without replacing an existing file."""
        # Reserve the filename exclusively first; sqlite3.connect alone would overwrite it.
        with destination.open("xb"):
            pass
        try:
            target = sqlite3.connect(destination)
            try:
                self.db.backup(target)
            finally:
                target.close()
        except Exception:
            destination.unlink(missing_ok=True)
            raise
