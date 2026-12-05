from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from threading import RLock


class ConversationMemory:
    """Shared desktop conversation. Private projects use their own store."""

    def __init__(self, max_turns: int = 12, path: Path | None = None):
        self._lock = RLock()
        self.set_max_turns(max_turns)
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path or ':memory:', check_same_thread=False)
        with self._db:
            self._db.execute('PRAGMA secure_delete = ON')
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS turns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, user_text TEXT NOT NULL,
                    assistant_text TEXT
                )
            """)

    def set_max_turns(self, max_turns: int) -> None:
        with self._lock:
            self.max_turns = max(2, int(max_turns))

    def start(self, user_text: str) -> int:
        with self._lock, self._db, closing(self._db.execute(
            "INSERT INTO turns(user_text) VALUES (?)", (user_text,)
        )) as cursor:
            return cursor.lastrowid

    def finish(self, turn: int, assistant_text: str) -> None:
        with self._lock, self._db:
            self._db.execute(
                "UPDATE turns SET assistant_text = ? WHERE id = ? AND assistant_text IS NULL",
                (assistant_text, turn),
            )

    def history(self, limit: int = 100) -> list[dict]:
        with self._lock:
            turns = self._db.execute(
                'SELECT id, user_text, assistant_text FROM turns ORDER BY id DESC LIMIT ?', (limit,)
            ).fetchall()
        messages = []
        for turn, user, assistant in reversed(turns):
            messages.append({'id': turn, 'role': 'user', 'content': user})
            if assistant is not None:
                messages.append({'id': turn, 'role': 'assistant', 'content': assistant})
        return messages

    def snapshot(self) -> list[dict[str, str]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT user_text, assistant_text FROM turns WHERE assistant_text IS NOT NULL ORDER BY id DESC LIMIT ?",
                (self.max_turns,),
            ).fetchall()
        return [{'role': role, 'content': value} for row in reversed(rows)
                for role, value in zip(('user', 'assistant'), row)]

    def clear(self) -> None:
        with self._lock, self._db:
            self._db.execute('DELETE FROM turns')
