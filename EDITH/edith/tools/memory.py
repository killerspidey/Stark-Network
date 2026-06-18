"""
E.D.I.T.H. Vector Memory
Persistent ChromaDB store for research findings, notes, and recalled intel.
Enables semantic search across everything EDITH has ever researched.

No API key needed — runs locally.
Install: pip install chromadb sentence-transformers
"""
from __future__ import annotations
import os
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional

_DB_PATH  = os.getenv("VECTOR_DB_PATH", str(Path.home() / ".edith" / "vectordb"))
_client   = None
_collection = None


def _get_collection():
    global _client, _collection
    if _collection is not None:
        return _collection
    try:
        import chromadb
        from chromadb.utils import embedding_functions
        Path(_DB_PATH).mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=_DB_PATH)
        emb_fn  = embedding_functions.DefaultEmbeddingFunction()
        _collection = _client.get_or_create_collection(
            name="edith_memory",
            embedding_function=emb_fn,
            metadata={"hnsw:space": "cosine"},
        )
        return _collection
    except ImportError:
        return None
    except Exception:
        return None


def _doc_id(text: str) -> str:
    return hashlib.md5(text[:200].encode()).hexdigest()


def register(mcp):

    @mcp.tool()
    def remember_intel(content: str, topic: str = "", source: str = "") -> str:
        """
        Store a piece of research, intel, or information in EDITH's persistent memory.
        Use this to save important findings for later recall.

        Args:
            content: The text/information to store
            topic:   Optional topic tag (e.g. 'cybersecurity', 'target: acme.com')
            source:  Optional source URL or reference
        """
        coll = _get_collection()
        if coll is None:
            return (
                "Vector memory not available, sir. "
                "Install: pip install chromadb sentence-transformers"
            )

        doc_id = _doc_id(content)
        metadata = {
            "topic":      topic or "general",
            "source":     source or "manual",
            "timestamp":  datetime.now().isoformat(),
        }

        try:
            coll.upsert(
                ids=[doc_id],
                documents=[content],
                metadatas=[metadata],
            )
            preview = content[:80] + ("..." if len(content) > 80 else "")
            return f"Stored in memory, sir: '{preview}'"
        except Exception as e:
            return f"Memory store failed: {e}"

    @mcp.tool()
    def recall_intel(query: str, max_results: int = 5) -> str:
        """
        Search EDITH's persistent memory for relevant stored intel.
        Use when the user asks 'what do you know about X?' or 'recall your research on Y'.

        Args:
            query:       Natural language query
            max_results: Number of results to return (default 5)
        """
        coll = _get_collection()
        if coll is None:
            return "Vector memory not available. Install: pip install chromadb sentence-transformers"

        try:
            count = coll.count()
            if count == 0:
                return "Memory is empty, sir. Nothing stored yet."

            results = coll.query(
                query_texts=[query],
                n_results=min(max_results, count),
            )

            docs      = results.get("documents",  [[]])[0]
            metas     = results.get("metadatas",  [[]])[0]
            distances = results.get("distances",  [[]])[0]

            if not docs:
                return f"No relevant intel found for: '{query}'"

            lines = [f"Recalled {len(docs)} memory fragment(s) for '{query}':\n"]
            for i, (doc, meta, dist) in enumerate(zip(docs, metas, distances)):
                similarity = max(0, 1 - dist)
                lines.append(
                    f"[{i+1}] Topic: {meta.get('topic','?')} | "
                    f"Source: {meta.get('source','?')} | "
                    f"Relevance: {similarity:.0%}\n"
                    f"{doc[:400]}{'...' if len(doc) > 400 else ''}"
                )
            return "\n\n".join(lines)
        except Exception as e:
            return f"Memory recall failed: {e}"

    @mcp.tool()
    def memory_status() -> str:
        """Check how many items are stored in EDITH's memory and its status."""
        coll = _get_collection()
        if coll is None:
            return "Vector memory offline. Install: pip install chromadb sentence-transformers"
        try:
            count = coll.count()
            return (
                f"Memory online, sir. {count} item{'s' if count != 1 else ''} stored. "
                f"DB path: {_DB_PATH}"
            )
        except Exception as e:
            return f"Memory status check failed: {e}"

    @mcp.tool()
    def clear_memory(confirm: str = "") -> str:
        """
        Clear all stored intel from EDITH's memory.
        Requires confirm='YES' to prevent accidental deletion.

        Args:
            confirm: Must be 'YES' to proceed
        """
        if confirm != "YES":
            return "Confirmation required. Call with confirm='YES' to wipe memory."
        coll = _get_collection()
        if coll is None:
            return "Memory not available."
        try:
            global _collection
            _client.delete_collection("edith_memory")
            _collection = None
            return "Memory wiped, sir. Clean slate."
        except Exception as e:
            return f"Could not clear memory: {e}"
