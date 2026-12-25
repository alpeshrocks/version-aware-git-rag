"""One searchable index over every section wording, and the five ways of using it."""

import hashlib
import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal, get_args

import numpy as np
import numpy.typing as npt

from rag_through_time.bm25 import BM25Index
from rag_through_time.corpus import Corpus
from rag_through_time.embed import Embedder, Vectors, cached_documents
from rag_through_time.lineage import Lineage, SectionVersion
from rag_through_time.markdown import blocks, sentences
from rag_through_time.timeparse import TimeTarget, parse_time, without_time

Arm = Literal["latest", "flat", "recency", "filter", "interval"]
ARMS: tuple[Arm, ...] = get_args(Arm)
Scores = npt.NDArray[np.float64]
RRF_K = 60
DEPTH = 60


@dataclass(frozen=True)
class Settings:
    """Values chosen on the development questions; see results/tuning.json."""

    decay_per_year: float = 0.0
    pool_other_versions: float = 0.0
    top_k: int = 5


@dataclass(frozen=True)
class ChangeRecord:
    """What one release removed from and added to one section."""

    lid: str
    release: int
    before: SectionVersion
    after: SectionVersion
    removed: tuple[str, ...]
    added: tuple[str, ...]


@dataclass(frozen=True)
class Served:
    """One piece of context handed to the reader."""

    lid: str
    version: SectionVersion
    text: str
    change: ChangeRecord | None = None


def estimated_tokens(text: str) -> int:
    """Four characters to a token: a rough, model-free estimate, the same for every arm."""
    return math.ceil(len(text) / 4)


def change_records(lineage: Lineage) -> list[ChangeRecord]:
    timeline = sorted(
        ((span.first, version) for version in lineage.versions for span in version.spans),
        key=lambda row: row[0],
    )
    out = []
    for (_, before), (release, after) in itertools.pairwise(timeline):
        old, new = sentences(before.text), sentences(after.text)
        removed = tuple(s for s in old if s not in new)
        added = tuple(s for s in new if s not in old)
        if removed or added:
            out.append(ChangeRecord(lineage.lid, release, before, after, removed, added))
    return out


def _ranks(scores: Scores, depth: int) -> dict[int, int]:
    """Position to rank (from 1) for the best positive scores, ties in index order."""
    order = np.lexsort((np.arange(len(scores)), -scores))[:depth]
    return {int(i): rank for rank, i in enumerate(order, start=1) if scores[i] > 0.0}


def _fuse(rankings: Sequence[dict[int, int]]) -> dict[int, float]:
    """Reciprocal rank fusion."""
    totals: dict[int, float] = {}
    for ranking in rankings:
        for item, rank in ranking.items():
            totals[item] = totals.get(item, 0.0) + 1.0 / (RRF_K + rank)
    return totals


class TimeIndex:
    """BM25 over whole sections, plus optional vectors over their paragraphs."""

    def __init__(
        self, corpus: Corpus, embedder: Embedder | None = None, cache: Path | None = None
    ) -> None:
        self.corpus = corpus
        self.embedder = embedder
        self.versions = [v for lineage in corpus.lineages for v in lineage.versions]
        self.lids = [lineage.lid for lineage in corpus.lineages for _ in lineage.versions]
        self.by_lid = {lineage.lid: lineage for lineage in corpus.lineages}
        headed = [f"{' > '.join(v.headings)}\n{v.text}" for v in self.versions]
        self.bm25 = BM25Index([v.uid for v in self.versions], headed)
        self._in_latest = np.array([v.valid_at(corpus.latest) for v in self.versions])
        newest = [i for i, keep in enumerate(self._in_latest) if keep]
        self._newest = np.array(newest, dtype=np.int64)
        self._bm25_latest = BM25Index(
            [self.versions[i].uid for i in newest], [headed[i] for i in newest]
        )
        end = date.fromisoformat(corpus.releases[-1].date)
        self._age_years = np.array(
            [
                (end - date.fromisoformat(corpus.releases[v.first].date)).days / 365.25
                for v in self.versions
            ]
        )
        self.changes = [c for lineage in corpus.lineages for c in change_records(lineage)]
        self._change_bm25 = BM25Index(
            [f"{c.lid}@{c.release}" for c in self.changes],
            [
                "\n".join([" > ".join(c.after.headings[-2:]), *c.removed, *c.added])
                for c in self.changes
            ],
        )
        self._passages: list[str] = []
        self._owners: list[npt.NDArray[np.int64]] = []
        self._vectors: Vectors | None = None
        self._asked: dict[str, Vectors] = {}
        if embedder is not None:
            self._embed(embedder, cache)

    def _embed(self, embedder: Embedder, cache: Path | None) -> None:
        """Embed each distinct paragraph once; a section scores as its best paragraph."""
        owners: dict[str, list[int]] = {}
        for i, version in enumerate(self.versions):
            for block in blocks(version.text):
                owners.setdefault(f"{version.headings[-1]}: {block[:1500]}", []).append(i)
        self._passages = list(owners)
        self._owners = [np.array(sorted(set(rows)), dtype=np.int64) for rows in owners.values()]
        self._vectors = (
            cached_documents(embedder, self._passages, cache)
            if cache is not None
            else embedder.embed_documents(self._passages)
        )

    def embed_questions(self, questions: Sequence[str], cache: Path) -> None:
        """Embed many questions at once and keep the vectors on disk for the next run."""
        if self.embedder is None or not questions:
            return
        bare = [without_time(q, parse_time(q, self.corpus)) for q in questions]
        bare = list(dict.fromkeys(bare))
        digest = hashlib.sha256("\0".join([self.embedder.name, *bare]).encode()).hexdigest()[:20]
        path = cache / f"questions-{digest}.npy"
        if path.exists():
            vectors = np.load(path)
        else:
            vectors = np.stack([self.embedder.embed_query(q) for q in bare])
            np.save(path, vectors)
        self._asked.update(zip(bare, vectors, strict=True))

    def _dense(self, question: str) -> Scores | None:
        if self.embedder is None or self._vectors is None:
            return None
        if question not in self._asked:
            self._asked[question] = self.embedder.embed_query(question)
        similarity = self._vectors @ self._asked[question]
        best = np.zeros(len(self.versions), dtype=np.float64)
        for passage, rows in enumerate(self._owners):
            value = float(similarity[passage])
            best[rows] = np.maximum(best[rows], value)
        return best

    def _scores(self, question: str) -> list[Scores]:
        lexical = np.asarray(self.bm25.scores(question), dtype=np.float64)
        dense = self._dense(question)
        return [lexical] if dense is None else [lexical, dense]

    def _serve(self, positions: Sequence[int], labelled: bool) -> list[Served]:
        out = []
        for i in positions:
            version = self.versions[i]
            head = f"[{version.path} | {' > '.join(version.headings)}]"
            if labelled:
                head += f"\n[Published in releases {self.corpus.label(version)}]"
            out.append(Served(self.lids[i], version, f"{head}\n{version.text}"))
        return out

    def retrieve(
        self,
        question: str,
        arm: Arm,
        settings: Settings,
        target: TimeTarget | None = None,
    ) -> list[Served]:
        target = target or parse_time(question, self.corpus)
        question = without_time(question, target)
        if arm == "latest":
            return self._latest(question, settings.top_k)
        scores = self._scores(question)
        if arm in {"flat", "recency"} or (arm == "filter" and target.kind == "when"):
            fused = _fuse([_ranks(s, DEPTH) for s in scores])
            if arm == "recency":
                fused = {
                    i: s * math.exp(-settings.decay_per_year * self._age_years[i])
                    for i, s in fused.items()
                }
            order = sorted(fused, key=lambda i: (-fused[i], i))
            return self._serve(order[: settings.top_k], labelled=arm == "filter")
        if arm == "interval" and target.kind == "when":
            return self._changes(question, scores, settings)
        return self._valid_at(scores, target.release, settings, pooled=arm == "interval")

    def _latest(self, question: str, k: int) -> list[Served]:
        lexical = np.zeros(len(self.versions), dtype=np.float64)
        lexical[self._newest] = self._bm25_latest.scores(question)
        dense = self._dense(question)
        scores = [lexical] if dense is None else [lexical, np.where(self._in_latest, dense, 0.0)]
        fused = _fuse([_ranks(s, DEPTH) for s in scores])
        order = sorted(fused, key=lambda i: (-fused[i], i))
        return self._serve(order[:k], labelled=False)

    def _valid_at(
        self, scores: list[Scores], release: int, settings: Settings, pooled: bool
    ) -> list[Served]:
        """Rank only wordings published in `release`.

        With pooling, a section also earns credit for its best other wording, so a question in
        today's words can reach a section that was worded differently at the time.
        """
        valid = np.array([v.valid_at(release) for v in self.versions])
        rankings = []
        for score in scores:
            usable = np.where(valid, score, 0.0)
            if pooled and settings.pool_other_versions > 0.0:
                best: dict[str, float] = {}
                for i, value in enumerate(score):
                    best[self.lids[i]] = max(best.get(self.lids[i], 0.0), float(value))
                weight = settings.pool_other_versions
                for i in map(int, np.flatnonzero(valid)):
                    usable[i] = (1.0 - weight) * score[i] + weight * best[self.lids[i]]
            rankings.append(_ranks(usable, DEPTH))
        fused = _fuse(rankings)
        order = sorted(fused, key=lambda i: (-fused[i], i))
        return self._serve(order[: settings.top_k], labelled=True)

    def _changes(self, question: str, scores: list[Scores], settings: Settings) -> list[Served]:
        """Find the section through any of its wordings, then the change that fits the question."""
        sections: dict[str, float] = {}
        for i, value in _fuse([_ranks(s, DEPTH) for s in scores]).items():
            sections[self.lids[i]] = max(sections.get(self.lids[i], 0.0), value)
        by_section = {
            lid: rank
            for rank, lid in enumerate(sorted(sections, key=lambda x: -sections[x]), start=1)
        }
        direct = _ranks(np.asarray(self._change_bm25.scores(question), dtype=np.float64), DEPTH)
        totals = {
            i: 1.0 / (RRF_K + rank)
            + (
                1.0 / (RRF_K + by_section[self.changes[i].lid])
                if self.changes[i].lid in by_section
                else 0.0
            )
            for i, rank in direct.items()
        }
        order = sorted(totals, key=lambda i: (-totals[i], i))[: settings.top_k]
        return [self._serve_change(self.changes[i]) for i in order]

    def _serve_change(self, change: ChangeRecord) -> Served:
        release = self.corpus.releases[change.release]
        lines = [
            f"[{change.after.path} | {' > '.join(change.after.headings)}]",
            f"[Changed in release {release.name}, {release.date}]",
            *(f"Before: {s}" for s in change.removed),
            *(f"After: {s}" for s in change.added),
        ]
        return Served(change.lid, change.after, "\n".join(lines), change)
