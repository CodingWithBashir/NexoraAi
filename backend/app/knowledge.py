"""Knowledge base: documents are chunked and searched with BM25 (no embedding model needed).

The agent queries it with the ``search_knowledge`` tool and chat retrieves from it automatically,
so answers can cite the user's own documents. The index lives in ``<workspace>/_knowledge/index.json``.
"""

from __future__ import annotations

import json
import math
import re
import threading
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .config import settings

_WORD = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
_STOP = set(
    "a an the and or of to for in on with by is are was were be been it this that these those we our you your i me my "
    "as at from but not no so if then than there their they them he she his her its into about over can will would should "
    "could do does did has have had what which who whom how why when where all any each more most other some such only own".split()
)


def tokenize(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 1]


def chunk(text: str, size: int = 900, overlap: int = 150) -> list[str]:
    """Paragraph-aware chunks of roughly ``size`` characters."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    buf = ""
    for p in paras:
        while len(p) > size:  # very long paragraph: hard split
            chunks.append((buf + "\n\n" + p[:size]).strip() if buf else p[:size])
            buf = ""
            p = p[size - overlap :]
        if len(buf) + len(p) + 2 > size and buf:
            chunks.append(buf)
            buf = buf[-overlap:] + "\n\n" + p if overlap else p
        else:
            buf = f"{buf}\n\n{p}" if buf else p
    if buf.strip():
        chunks.append(buf.strip())
    return chunks


@dataclass
class Hit:
    source_id: str
    source: str
    chunk: int
    text: str
    score: float


class KnowledgeIndex:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or settings.workspace / "_knowledge" / "index.json"
        self._lock = threading.Lock()
        self.docs: dict[str, dict] = {}
        if self.path.exists():
            try:
                self.docs = json.loads(self.path.read_text())
            except (OSError, json.JSONDecodeError):
                self.docs = {}
        self._rebuild()

    def _rebuild(self) -> None:
        self._postings: list[tuple[str, int, Counter, int]] = []
        df: Counter = Counter()
        for sid, d in self.docs.items():
            for i, text in enumerate(d["chunks"]):
                tf = Counter(tokenize(text))
                self._postings.append((sid, i, tf, sum(tf.values())))
                df.update(tf.keys())
        self._df = df
        n = len(self._postings) or 1
        self._avgdl = sum(p[3] for p in self._postings) / n if self._postings else 1.0

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.docs))

    def add(self, source_id: str, name: str, text: str) -> int:
        with self._lock:
            chunks = chunk(text)
            self.docs[source_id] = {"name": name, "chunks": chunks}
            self._rebuild()
            self._save()
            return len(chunks)

    def remove(self, source_id: str) -> None:
        with self._lock:
            if self.docs.pop(source_id, None) is not None:
                self._rebuild()
                self._save()

    def search(self, query: str, k: int = 5, k1: float = 1.5, b: float = 0.75, allowed: set[str] | None = None) -> list[Hit]:
        """BM25 over all chunks. ``allowed`` limits results to those source ids (per-user knowledge)."""
        q = tokenize(query)
        if not q or not self._postings:
            return []
        n = len(self._postings)
        scored: list[tuple[float, str, int]] = []
        for sid, i, tf, dl in self._postings:
            if allowed is not None and sid not in allowed:
                continue
            s = 0.0
            for term in q:
                f = tf.get(term)
                if not f:
                    continue
                idf = math.log(1 + (n - self._df[term] + 0.5) / (self._df[term] + 0.5))
                s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / self._avgdl))
            if s > 0:
                scored.append((s, sid, i))
        scored.sort(reverse=True)
        return [Hit(sid, self.docs[sid]["name"], i, self.docs[sid]["chunks"][i], round(s, 3)) for s, sid, i in scored[:k]]


def allowed_sources(user: str | None) -> set[str] | None:
    """Source ids a user may search (``None`` = everything, single-user mode)."""
    if user is None:
        return None
    from .store import store  # noqa: PLC0415 — avoid an import cycle

    return {s["id"] for s in store.knowledge_sources if s.get("owner") == user}


_index: KnowledgeIndex | None = None


def get_index() -> KnowledgeIndex:
    global _index
    if _index is None:
        _index = KnowledgeIndex()
    return _index
