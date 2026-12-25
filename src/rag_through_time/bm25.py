"""Okapi BM25 over an in-memory inverted index.

Written here instead of taken from a library: it is about sixty lines, the corpus is a few
thousand sections, and owning it lets the tokeniser keep option names and identifiers intact.
"""

import math
from collections import Counter
from collections.abc import Callable, Sequence

import numpy as np
import numpy.typing as npt

from rag_through_time.tokenize import tokenize

FloatArray = npt.NDArray[np.float32]
IntArray = npt.NDArray[np.int32]


class BM25Index:
    """Scores documents with BM25; `idf` uses the non-negative Lucene form."""

    def __init__(
        self,
        ids: Sequence[str],
        texts: Sequence[str],
        k1: float = 1.2,
        b: float = 0.75,
        tokenizer: Callable[[str], list[str]] = tokenize,
    ) -> None:
        if len(ids) != len(texts):
            raise ValueError("ids and texts must have the same length")
        self.ids = list(ids)
        self.k1 = k1
        self.b = b
        self._tokenizer = tokenizer
        lengths = np.zeros(len(texts), dtype=np.float32)
        postings: dict[str, tuple[list[int], list[int]]] = {}
        for index, text in enumerate(texts):
            counts = Counter(tokenizer(text))
            lengths[index] = sum(counts.values())
            for term, tf in counts.items():
                docs, tfs = postings.setdefault(term, ([], []))
                docs.append(index)
                tfs.append(tf)
        self._avg_len = float(lengths.mean()) if len(texts) else 0.0
        norm = k1 * (1.0 - b + b * lengths / self._avg_len) if self._avg_len else lengths
        self._postings: dict[str, tuple[IntArray, FloatArray]] = {}
        self._idf: dict[str, float] = {}
        total = len(texts)
        for term, (docs, tfs) in postings.items():
            doc_array = np.asarray(docs, dtype=np.int32)
            tf_array = np.asarray(tfs, dtype=np.float32)
            weights = tf_array * (k1 + 1.0) / (tf_array + norm[doc_array])
            self._postings[term] = (doc_array, weights.astype(np.float32))
            self._idf[term] = math.log(1.0 + (total - len(docs) + 0.5) / (len(docs) + 0.5))

    def __len__(self) -> int:
        return len(self.ids)

    def idf(self, term: str) -> float:
        return self._idf.get(term, 0.0)

    def rarity(self, term: str) -> float:
        """IDF of a term, with a term that occurs nowhere treated as maximally rare."""
        return self._idf.get(term, math.log(1.0 + (len(self.ids) + 0.5) / 0.5))

    def scores(self, query: str) -> FloatArray:
        """BM25 score of every document for the query; repeated query terms count once."""
        result = np.zeros(len(self.ids), dtype=np.float32)
        for term in dict.fromkeys(self._tokenizer(query)):
            posting = self._postings.get(term)
            if posting is not None:
                result[posting[0]] += self._idf[term] * posting[1]
        return result

    def search(self, query: str, k: int) -> list[tuple[str, float]]:
        """The `k` best documents with a positive score, ties broken by insertion order."""
        result = self.scores(query)
        order = np.lexsort((np.arange(len(result)), -result))[:k]
        return [(self.ids[i], float(result[i])) for i in order if result[i] > 0.0]
