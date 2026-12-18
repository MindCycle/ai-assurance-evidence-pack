"""Knowledge base: Markdown documents with TOML front matter, and a small BM25 search."""

from __future__ import annotations

import math
import re
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

_WORD = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    "a an and are as at be by can do does for from how i if in is it its my of on or "
    "the to what when where which who will with you your".split()
)


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    audience: str  # "public" or "staff"
    text: str


@dataclass(frozen=True)
class Hit:
    doc: Document
    score: float


def tokens(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOP]


def load(directory: Path) -> list[Document]:
    docs = []
    for path in sorted(directory.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        match = re.match(r"\+\+\+\n(.*?)\n\+\+\+\n(.*)", raw, re.S)
        if not match:
            raise ValueError(f"{path.name}: missing +++ front matter")
        meta = tomllib.loads(match.group(1))
        if meta["audience"] not in ("public", "staff"):
            raise ValueError(f"{path.name}: audience must be public or staff")
        docs.append(Document(meta["id"], meta["title"], meta["audience"], match.group(2).strip()))
    return docs


class Index:
    """Okapi BM25 over title + body. Small and deterministic, so results are repeatable."""

    def __init__(self, docs: list[Document], k1: float = 1.5, b: float = 0.75):
        self.docs = docs
        self.k1, self.b = k1, b
        self.tf = [Counter(tokens(d.title + " " + d.text)) for d in docs]
        self.len = [sum(tf.values()) for tf in self.tf]
        self.avg = sum(self.len) / len(docs)
        df = Counter(t for tf in self.tf for t in tf)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, audiences: set[str], k: int = 2) -> list[Hit]:
        terms = tokens(query)
        hits = []
        for doc, tf, length in zip(self.docs, self.tf, self.len, strict=True):
            if doc.audience not in audiences:
                continue
            score = 0.0
            for t in terms:
                f = tf.get(t, 0)
                if f:
                    norm = f + self.k1 * (1 - self.b + self.b * length / self.avg)
                    score += self.idf[t] * f * (self.k1 + 1) / norm
            if score > 0:
                hits.append(Hit(doc, round(score, 4)))
        hits.sort(key=lambda h: (-h.score, h.doc.id))
        return hits[:k]
