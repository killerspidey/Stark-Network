"""
Stark Network — RAG Memory System
Replaces JARVIS's SQLite keyword search with ChromaDB semantic retrieval.

Three layers:
1. Working memory  — last 10 conversation turns (in-process, not persisted)
2. Episodic memory — conversation summaries embedded in ChromaDB
3. Fact memory     — user-stated facts, also embedded and retrievable

All three are queried at inference time to build context.
Falls back to SQLite if ChromaDB is not installed.
"""
from __future__ import annotations
import os
import json
import sqlite3
import hashlib
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any


class RAGMemory:
    """
    Semantic memory using ChromaDB + sentence-transformers.
    Falls back to SQLite keyword search if ChromaDB unavailable.
    """

    SUMMARY_EVERY_N_TURNS = 5   # Summarise conversation every N turns

    def __init__(self, data_dir: str | None = None):
        try:
            from shared.config import get_config
        except ImportError:
            # Fallback: compute path manually
            import sys
            from pathlib import Path as _P
            _net = _P(__file__).parent.parent
            if str(_net) not in sys.path:
                sys.path.insert(0, str(_net))
            from shared.config import get_config
        cfg = get_config()
        self._dir  = Path(data_dir or cfg.data_dir)
        self._vdir = Path(cfg.vector_db_path)
        self._dir.mkdir(parents=True,  exist_ok=True)
        self._vdir.mkdir(parents=True, exist_ok=True)

        # Working memory (in-process, not persisted)
        self._working: List[Dict[str, str]] = []
        self._lock = threading.Lock()

        # Turn counter for summary triggering
        self._turn_count = 0

        # SQLite for facts + metadata
        self._sqlite = self._init_sqlite()

        # ChromaDB (optional)
        self._chroma_collection = None
        self._init_chroma()

    # ── SQLite setup ──────────────────────────────────────────────────────────

    def _init_sqlite(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            str(self._dir / "memory.db"),
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS facts (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                key        TEXT NOT NULL,
                value      TEXT NOT NULL,
                source     TEXT DEFAULT 'user',
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS episodes (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                summary    TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_facts_key ON facts(key);
        """)
        conn.commit()
        return conn

    # ── ChromaDB setup ────────────────────────────────────────────────────────

    def _init_chroma(self):
        try:
            import chromadb
            from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
            client = chromadb.PersistentClient(path=str(self._vdir))
            self._chroma_collection = client.get_or_create_collection(
                name="jarvis_memory",
                embedding_function=DefaultEmbeddingFunction(),
                metadata={"hnsw:space": "cosine"},
            )
        except ImportError:
            pass  # Graceful fallback to SQLite
        except Exception:
            pass

    # ── Working memory ────────────────────────────────────────────────────────

    def add_turn(self, role: str, content: str):
        """Add a conversation turn to working memory."""
        with self._lock:
            self._working.append({"role": role, "content": content})
            if len(self._working) > 20:  # Keep last 10 turns (20 messages)
                self._working = self._working[-20:]
            self._turn_count += 1

        # Every N turns, generate and store a summary
        if self._turn_count % self.SUMMARY_EVERY_N_TURNS == 0:
            self._summarise_working_memory()

    def get_working_memory(self, n_turns: int = 8) -> List[Dict[str, str]]:
        """Return last N turns for LLM context."""
        with self._lock:
            return list(self._working[-(n_turns * 2):])

    # ── Episodic memory ───────────────────────────────────────────────────────

    def _summarise_working_memory(self):
        """Summarise recent conversation turns and embed into ChromaDB."""
        with self._lock:
            recent = list(self._working[-10:])
        if not recent:
            return

        try:
            try:
                from shared.llm import call_fast
            except ImportError:
                return  # Skip summarisation if llm unavailable
            conv_text = "\n".join(
                f"{m['role'].upper()}: {m['content'][:200]}"
                for m in recent
            )
            summary = call_fast(
                "You summarise conversations in 1-2 sentences. "
                "Focus on what was discussed and any decisions made. "
                "Be factual and concise.",
                f"Conversation:\n{conv_text}\n\nSummary:",
                max_tokens=100,
            )
            if summary:
                self._store_episode(summary)
        except Exception:
            pass

    def _store_episode(self, summary: str):
        """Store a conversation summary in both SQLite and ChromaDB."""
        ts  = datetime.now().isoformat()
        doc = f"[{ts[:10]}] {summary}"
        doc_id = hashlib.md5(doc.encode()).hexdigest()

        # SQLite
        self._sqlite.execute(
            "INSERT INTO episodes (summary) VALUES (?)", (doc,)
        )
        self._sqlite.commit()

        # ChromaDB
        if self._chroma_collection:
            try:
                self._chroma_collection.upsert(
                    ids=[doc_id],
                    documents=[doc],
                    metadatas=[{"type": "episode", "ts": ts}],
                )
            except Exception:
                pass

    def recall(self, query: str, n: int = 5) -> str:
        """
        Retrieve relevant memories for a query.
        Returns a formatted context string for injection into the LLM prompt.
        """
        results = []

        # ChromaDB semantic search
        if self._chroma_collection:
            try:
                count = self._chroma_collection.count()
                if count > 0:
                    hits = self._chroma_collection.query(
                        query_texts=[query],
                        n_results=min(n, count),
                    )
                    docs      = (hits.get("documents") or [[]])[0]
                    distances = (hits.get("distances")  or [[]])[0]
                    for doc, dist in zip(docs, distances):
                        if dist < 0.8:  # Relevance threshold
                            results.append(doc)
            except Exception:
                pass

        # SQLite keyword fallback
        if not results:
            q = f"%{query.lower()}%"
            rows = self._sqlite.execute(
                "SELECT value FROM facts WHERE LOWER(key) LIKE ? OR LOWER(value) LIKE ? "
                "ORDER BY updated_at DESC LIMIT ?",
                (q, q, n)
            ).fetchall()
            results = [r["value"] for r in rows]

        if not results:
            return ""

        return "## Relevant memory:\n" + "\n".join(f"- {r}" for r in results[:5])

    # ── Fact store ────────────────────────────────────────────────────────────

    def remember_fact(self, key: str, value: str, source: str = "user"):
        """Store a named fact persistently."""
        key_lower = key.lower().strip()
        existing = self._sqlite.execute(
            "SELECT id FROM facts WHERE key = ?", (key_lower,)
        ).fetchone()

        if existing:
            self._sqlite.execute(
                "UPDATE facts SET value=?, source=?, updated_at=datetime('now') WHERE key=?",
                (value, source, key_lower),
            )
        else:
            self._sqlite.execute(
                "INSERT INTO facts (key, value, source) VALUES (?,?,?)",
                (key_lower, value, source),
            )
        self._sqlite.commit()

        # Also embed the fact
        if self._chroma_collection:
            try:
                doc_id = hashlib.md5(key_lower.encode()).hexdigest()
                self._chroma_collection.upsert(
                    ids=[doc_id],
                    documents=[f"{key}: {value}"],
                    metadatas=[{"type": "fact", "key": key_lower}],
                )
            except Exception:
                pass

    def recall_fact(self, key: str) -> str | None:
        """Exact or fuzzy fact lookup."""
        row = self._sqlite.execute(
            "SELECT value FROM facts WHERE key = ?", (key.lower(),)
        ).fetchone()
        if row:
            return row["value"]
        row = self._sqlite.execute(
            "SELECT key, value FROM facts WHERE LOWER(key) LIKE ? OR LOWER(value) LIKE ? "
            "ORDER BY updated_at DESC LIMIT 1",
            (f"%{key.lower()}%", f"%{key.lower()}%"),
        ).fetchone()
        return f"{row['key']}: {row['value']}" if row else None

    def all_facts(self) -> List[Dict]:
        rows = self._sqlite.execute(
            "SELECT key, value, source, updated_at FROM facts ORDER BY updated_at DESC LIMIT 50"
        ).fetchall()
        return [dict(r) for r in rows]

    def status(self) -> str:
        n_facts    = self._sqlite.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        n_episodes = self._sqlite.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
        n_working  = len(self._working)
        chroma_ok  = self._chroma_collection is not None
        chroma_n   = self._chroma_collection.count() if chroma_ok else 0
        return (
            f"Memory: {n_facts} facts, {n_episodes} episodes, "
            f"{n_working} working turns. "
            f"ChromaDB: {'online' if chroma_ok else 'offline (install chromadb)'} "
            f"({chroma_n} vectors)."
        )
