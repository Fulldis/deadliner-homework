"""
Simple storage for messages and deadlines
"""

import logging
import sqlite3
from datetime import datetime
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)


class Storage:
    """Simple SQLite storage"""

    def __init__(self, db_path: str = "deadlines.db"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self):
        """Create tables"""
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                chat_id INTEGER,
                message_id INTEGER,
                user_name TEXT,
                text TEXT,
                timestamp TEXT,
                PRIMARY KEY (chat_id, message_id)
            )
        """
        )

        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS deadlines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER,
                chat_name TEXT,
                task TEXT,
                deadline TEXT,
                time TEXT,
                source TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """
        )

        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_updates (
                chat_id INTEGER PRIMARY KEY,
                last_processed TEXT
            )
        """
        )

        self.conn.commit()

    def add_message(
        self, chat_id: int, message_id: int, user_name: str, text: str, timestamp: str
    ):
        try:
            self.conn.execute(
                "INSERT OR IGNORE INTO messages VALUES (?, ?, ?, ?, ?)",
                (chat_id, message_id, user_name, text, timestamp),
            )
            self.conn.commit()
        except Exception as e:
            logger.error(f"Error adding message: {e}")

    def get_messages_for_chat(self, chat_id: int) -> List[Dict]:
        """Get all unprocessed messages for a specific chat"""
        rows = self.conn.execute(
            "SELECT * FROM messages WHERE chat_id = ?", (chat_id,)
        ).fetchall()
        return [
            {
                "message_id": row["message_id"],
                "user_name": row["user_name"],
                "text": row["text"],
                "timestamp": row["timestamp"],
            }
            for row in rows
        ]

    def get_chats_with_messages(self) -> List[int]:
        """Get list of chat_ids that have unprocessed messages"""
        rows = self.conn.execute("SELECT DISTINCT chat_id FROM messages").fetchall()
        return [row["chat_id"] for row in rows]

    def delete_messages(self, chat_id: int):
        """Delete all messages for a chat after processing"""
        self.conn.execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
        self.conn.commit()

    def replace_deadlines(self, chat_id: int, chat_name: str, deadlines: List[Dict]):
        """Replace all deadlines for a chat (aggregation approach)"""
        today = datetime.now().strftime("%Y-%m-%d")
        self.conn.execute("DELETE FROM deadlines WHERE chat_id = ?", (chat_id,))

        added = 0
        for dl in deadlines:
            if dl["deadline"] < today:
                logger.debug(f"Skipping old deadline: {dl['task']} ({dl['deadline']})")
                continue

            self.conn.execute(
                "INSERT INTO deadlines (chat_id, chat_name, task, deadline, time, source) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    chat_id,
                    chat_name,
                    dl["task"],
                    dl["deadline"],
                    dl.get("time"),
                    dl["source"],
                ),
            )
            added += 1

        self.conn.commit()
        logger.info(
            f"Replaced deadlines for chat {chat_id} ({chat_name}): {added} deadlines"
        )

    def get_deadlines_for_chat(self, chat_id: int) -> List[Dict]:
        """Get all deadlines for a specific chat"""
        rows = self.conn.execute(
            "SELECT * FROM deadlines WHERE chat_id = ? ORDER BY deadline", (chat_id,)
        ).fetchall()

        return [
            {
                "task": row["task"],
                "deadline": row["deadline"],
                "time": row["time"],
                "source": row["source"],
            }
            for row in rows
        ]

    def get_deadlines_for_chats(
        self, chat_ids: List[int]
    ) -> List[Tuple[int, str, Dict]]:
        """Get deadlines from specified chats"""
        if not chat_ids:
            return []

        placeholders = ",".join("?" * len(chat_ids))
        rows = self.conn.execute(
            f"SELECT * FROM deadlines WHERE chat_id IN ({placeholders}) ORDER BY deadline, time",
            chat_ids,
        ).fetchall()

        return [
            (
                row["chat_id"],
                row["chat_name"],
                {
                    "task": row["task"],
                    "deadline": row["deadline"],
                    "time": row["time"],
                    "source": row["source"],
                },
            )
            for row in rows
        ]

    def cleanup_old_deadlines(self):
        """Remove deadlines that have passed"""
        today = datetime.now().strftime("%Y-%m-%d")
        self.conn.execute("DELETE FROM deadlines WHERE deadline < ?", (today,))
        self.conn.commit()

    def get_last_processed(self, chat_id: int) -> str:
        """Get last processing time for a chat"""
        row = self.conn.execute(
            "SELECT last_processed FROM chat_updates WHERE chat_id = ?", (chat_id,)
        ).fetchone()
        return row["last_processed"] if row else None

    def update_last_processed(self, chat_id: int):
        """Update last processing time for a chat"""
        now = datetime.now().isoformat()
        self.conn.execute(
            "INSERT OR REPLACE INTO chat_updates (chat_id, last_processed) VALUES (?, ?)",
            (chat_id, now),
        )
        self.conn.commit()

    def close(self):
        self.conn.close()
