"""
J.A.R.V.I.S. Memory  — v2.0
Now uses ChromaDB semantic retrieval (RAG) if available,
falls back to SQLite keyword search.

Wraps shared/memory.py RAGMemory — JARVIS is the only agent
that needs the full RAG stack locally (the others use EDITH for research).
"""
from __future__ import annotations
import os
import sys
import sqlite3
from pathlib import Path
from typing import Optional, List, Dict, Any
from ..core.debug import debug_log
from ..core.config import get_config


class Memory:
    """
    JARVIS persistent memory.
    Uses RAGMemory (ChromaDB) if shared/ is on path, SQLite otherwise.
    API is identical in both cases — callers don't need to know.
    """

    def __init__(self, db_path: Optional[str] = None):
        cfg = get_config()

        # Try RAG memory first
        self._rag = None
        try:
            net_root = Path(__file__).parent.parent.parent.parent
            if str(net_root) not in sys.path:
                sys.path.insert(0, str(net_root))
            from shared.memory import RAGMemory
            self._rag = RAGMemory(data_dir=str(Path.home() / ".jarvis_network"))
            debug_log("RAGMemory online", "memory")
        except Exception as e:
            debug_log(f"RAGMemory unavailable, using SQLite: {e}", "memory")

        # SQLite fallback (always initialised as safety net)
        self.db_path  = db_path or cfg.memory_db
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None
        self._init_sqlite()

    # ── SQLite init ───────────────────────────────────────────────────────────

    def _conn_get(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def _init_sqlite(self):
        conn = self._conn_get()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS facts (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                key        TEXT NOT NULL,
                value      TEXT NOT NULL,
                source     TEXT DEFAULT 'user',
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS conversations (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                role       TEXT NOT NULL,
                content    TEXT NOT NULL,
                timestamp  TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS preferences (
                key        TEXT PRIMARY KEY,
                value      TEXT NOT NULL,
                updated_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_facts_key  ON facts(key);
            CREATE INDEX IF NOT EXISTS idx_conv_ts    ON conversations(timestamp);
        """)
        conn.commit()

    # ── Public API (same whether RAG or SQLite) ───────────────────────────────

    def add_message(self, role: str, content: str):
        """Add conversation turn — goes to both RAG working memory and SQLite."""
        if self._rag:
            self._rag.add_turn(role, content)
        conn = self._conn_get()
        conn.execute(
            "INSERT INTO conversations (role, content) VALUES (?,?)", (role, content)
        )
        conn.commit()

    def get_recent_history(self, turns: int = 10) -> List[Dict[str, str]]:
        """Get recent turns for LLM context."""
        if self._rag:
            return self._rag.get_working_memory(n_turns=turns)
        conn = self._conn_get()
        rows = conn.execute(
            "SELECT role, content FROM conversations "
            "ORDER BY id DESC LIMIT ?", (turns * 2,)
        ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def recall(self, query: str) -> str:
        """Semantic (RAG) or keyword memory retrieval for context injection."""
        if self._rag:
            return self._rag.recall(query)
        # SQLite keyword fallback
        q    = f"%{query.lower()}%"
        conn = self._conn_get()
        rows = conn.execute(
            "SELECT key, value FROM facts "
            "WHERE LOWER(key) LIKE ? OR LOWER(value) LIKE ? "
            "ORDER BY updated_at DESC LIMIT 5",
            (q, q)
        ).fetchall()
        if not rows:
            return ""
        lines = [f"- {r['key']}: {r['value']}" for r in rows]
        return "## Relevant memory:\n" + "\n".join(lines)

    def remember(self, key: str, value: str, source: str = "user"):
        """Store a fact."""
        if self._rag:
            self._rag.remember_fact(key, value, source)
        # Always also write to SQLite
        conn = self._conn_get()
        existing = conn.execute(
            "SELECT id FROM facts WHERE key=?", (key.lower(),)
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE facts SET value=?, source=?, updated_at=datetime('now') WHERE key=?",
                (value, source, key.lower()),
            )
        else:
            conn.execute(
                "INSERT INTO facts (key, value, source) VALUES (?,?,?)",
                (key.lower(), value, source),
            )
        conn.commit()

    def recall_fact(self, key: str) -> Optional[str]:
        """Direct fact lookup by key."""
        if self._rag:
            return self._rag.recall_fact(key)
        conn = self._conn_get()
        row  = conn.execute(
            "SELECT value FROM facts WHERE key=?", (key.lower(),)
        ).fetchone()
        return row["value"] if row else None

    def all_facts(self, limit: int = 50) -> List[Dict]:
        conn = self._conn_get()
        rows = conn.execute(
            "SELECT key, value, source, updated_at FROM facts "
            "ORDER BY updated_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    def forget(self, key: str) -> bool:
        conn = self._conn_get()
        cur  = conn.execute("DELETE FROM facts WHERE key=?", (key.lower(),))
        conn.commit()
        return cur.rowcount > 0

    def clear_history(self):
        conn = self._conn_get()
        conn.execute("DELETE FROM conversations")
        conn.commit()
        if self._rag:
            self._rag._working.clear()

    def set_preference(self, key: str, value: Any):
        import json
        conn = self._conn_get()
        conn.execute(
            "INSERT OR REPLACE INTO preferences (key, value, updated_at) "
            "VALUES (?,?,datetime('now'))",
            (key, json.dumps(value)),
        )
        conn.commit()

    def get_preference(self, key: str, default: Any = None) -> Any:
        import json
        conn = self._conn_get()
        row  = conn.execute("SELECT value FROM preferences WHERE key=?", (key,)).fetchone()
        if row:
            try:
                return json.loads(row["value"])
            except Exception:
                return row["value"]
        return default

    def build_memory_context(self, query: str = "") -> str:
        """Build context string for LLM prompt (legacy compat)."""
        return self.recall(query) if query else ""

    def status(self) -> str:
        if self._rag:
            return self._rag.status()
        conn  = self._conn_get()
        facts = conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        turns = conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
        return f"Memory (SQLite): {facts} facts, {turns} conversation turns."

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None
