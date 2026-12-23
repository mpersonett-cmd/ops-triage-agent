"""A small, dependency-free BM25 (Okapi) retriever over KB articles."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from .kb import Article

_TOKEN = re.compile(r"[a-z0-9]+")
STOPWORDS = frozenset(
    """a an and are as at be but by can do does for from has have hi hello how i if in
    is it its me my no not of on or our please so that the their them then there this
    to us was we were what when where which who why will with you your thanks thank
    any get got just also would could should into about after before been being""".split()
)


def tokenize(text: str) -> list[str]:
    """Lowercase, split on non-alphanumerics, drop stopwords and naive plural 's'."""
    tokens = []
    for tok in _TOKEN.findall(text.lower()):
        if tok in STOPWORDS:
            continue
        if len(tok) > 3 and tok.endswith("s") and not tok.endswith(("ss", "us", "is")):
            tok = tok[:-1]
        tokens.append(tok)
    return tokens


@dataclass(frozen=True)
class Hit:
    article: Article
    score: float


class BM25:
    """Okapi BM25 with the usual k1/b parameters and a non-negative IDF."""

    def __init__(self, articles: Sequence[Article], k1: float = 1.5, b: float = 0.75) -> None:
        if not articles:
            raise ValueError("BM25 needs at least one document")
        self.articles = list(articles)
        self.k1 = k1
        self.b = b
        self._docs = [Counter(tokenize(a.search_text)) for a in self.articles]
        self._lengths = [sum(d.values()) for d in self._docs]
        self._avgdl = sum(self._lengths) / len(self._lengths)
        df: Counter[str] = Counter()
        for doc in self._docs:
            df.update(doc.keys())
        n = len(self._docs)
        self.idf = {term: math.log(1 + (n - f + 0.5) / (f + 0.5)) for term, f in df.items()}

    def score(self, query: str) -> list[float]:
        terms = tokenize(query)
        scores = []
        for doc, length in zip(self._docs, self._lengths, strict=True):
            total = 0.0
            for term in terms:
                tf = doc.get(term, 0)
                if not tf:
                    continue
                norm = tf + self.k1 * (1 - self.b + self.b * length / self._avgdl)
                total += self.idf[term] * tf * (self.k1 + 1) / norm
            scores.append(total)
        return scores

    def search(self, query: str, k: int = 3, min_score: float = 0.0) -> list[Hit]:
        scored = [
            Hit(article, s)
            for article, s in zip(self.articles, self.score(query), strict=True)
            if s > min_score
        ]
        # Sort by score, then ID, so ties are deterministic.
        scored.sort(key=lambda h: (-h.score, h.article.id))
        return scored[:k]
