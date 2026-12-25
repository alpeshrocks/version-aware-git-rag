"""Runs every arm over the questions, tunes on the development split and writes raw rows."""

import logging
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from rag_through_time.bench.metrics import Score, clustered, score
from rag_through_time.bench.phrase import Phrased, reject_reason
from rag_through_time.bench.questions import Question, build, digest
from rag_through_time.bench.stages import (
    SEED,
    Layout,
    append_jsonl,
    conditions,
    read_facts,
    read_jsonl,
    write_json,
)
from rag_through_time.corpus import load
from rag_through_time.embed import Embedder, HashingEmbedder, LocalModelEmbedder, find_model
from rag_through_time.search import ARMS, Arm, Settings, TimeIndex
from rag_through_time.timeparse import parse_time

log = logging.getLogger(__name__)

DECAYS = (0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.4)
POOLS = (0.0, 0.25, 0.5, 0.75, 1.0)
MEASURES = tuple(Score.__dataclass_fields__)
RETRIEVERS = ("model", "hashing", "bm25")


def stage_freeze(layout: Layout) -> dict[str, Any]:
    """Build the questions and record their hash. A frozen set can be checked, never replaced."""
    target = layout.benchmark / "questions.jsonl"
    corpus = load(layout.corpus)
    phrased = {
        p.fid: p for p in (Phrased(**r) for r in read_jsonl(layout.benchmark / "phrased.jsonl"))
    }
    facts = read_facts(layout)
    # The rules are applied again here, so a corrected rule needs no new model calls.
    for fact in facts:
        if fact.fid in phrased and phrased[fact.fid].question:
            phrased[fact.fid].rejected = reject_reason(fact, phrased[fact.fid])
    questions = build(corpus, facts, phrased, SEED)
    text = "".join(q.model_dump_json() + "\n" for q in questions)
    if target.exists() and target.read_text() != text:
        raise FileExistsError(f"{target} is frozen and no longer matches; delete it to start again")
    target.write_text(text)
    rejected: dict[str, int] = defaultdict(int)
    for item in phrased.values():
        rejected[item.rejected or "kept"] += 1
    counts: dict[str, dict[str, int]] = {"dev": defaultdict(int), "test": defaultdict(int)}
    for q in questions:
        counts[q.split][f"{q.group} {q.kind}"] += 1
    test = [q for q in questions if q.split == "test"]
    summary = {
        "facts_found": len(facts),
        "facts_phrased": len(phrased),
        "kept_by_writer": dict(Counter(p.writer for p in phrased.values() if not p.rejected)),
        "filter_outcomes": dict(rejected),
        "questions": {split: dict(sorted(c.items())) for split, c in counts.items()},
        "test_questions": len(test),
        "test_questions_by_writer": dict(Counter(q.writer for q in test)),
        "test_facts": len({q.fid for q in test}),
        "test_sections": len({q.lid for q in test}),
        "sha256_all": digest(questions),
        "sha256_test": digest(test),
    }
    write_json(layout.results / "frozen_testset.json", summary)
    return summary


def read_questions(layout: Layout, split: str) -> list[Question]:
    questions = [Question(**row) for row in read_jsonl(layout.benchmark / "questions.jsonl")]
    return [q for q in questions if q.split == split]


def make_embedder(layout: Layout, retriever: str) -> Embedder | None:
    if retriever == "bm25":
        return None
    if retriever == "hashing":
        return HashingEmbedder()
    folder = find_model([layout.root / ".data" / "models"])
    if folder is None:
        raise FileNotFoundError("the embedding model is not on this machine; use --retriever bm25")
    return LocalModelEmbedder(folder)


def load_index(layout: Layout, retriever: str) -> TimeIndex:
    """The index with paragraph vectors, and question vectors once the questions exist."""
    index = TimeIndex(load(layout.corpus), make_embedder(layout, retriever), layout.data)
    if index.embedder is not None:
        questions = [q for split in ("dev", "test") for q in read_questions(layout, split)]
        index.embed_questions([q.text for q in questions], layout.data)
    return index


def evaluate(
    index: TimeIndex, questions: Sequence[Question], arm: Arm, settings: Settings
) -> list[Score]:
    return [score(q, index.retrieve(q.text, arm, settings)) for q in questions]


def _objective(scores: Sequence[Score]) -> float:
    return float(
        np.mean([s.version_any for s in scores]) + np.mean([s.version_first for s in scores])
    )


def stage_tune(layout: Layout, retriever: str) -> Settings:
    """Choose the recency decay and the pooling weight on development questions only."""
    index = load_index(layout, retriever)
    questions = read_questions(layout, "dev")
    dated = [q for q in questions if q.kind != "when"]
    decays = {
        d: _objective(evaluate(index, dated, "recency", Settings(decay_per_year=d))) for d in DECAYS
    }
    pools = {
        p: _objective(evaluate(index, dated, "interval", Settings(pool_other_versions=p)))
        for p in POOLS
    }
    decay = max(decays, key=lambda d: (decays[d], -d))
    pool = max(pools, key=lambda p: (pools[p], -p))
    path = layout.results / "tuning.json"
    known = {} if not path.exists() else {r["retriever"]: r for r in read_json(path)}
    known[retriever] = {
        "retriever": retriever,
        "dev_questions": len(dated),
        "measure": "right version in the top 5 plus right version first, on development questions",
        "decay_per_year": {str(k): round(v, 4) for k, v in decays.items()},
        "pool_other_versions": {str(k): round(v, 4) for k, v in pools.items()},
        "chosen": {"decay_per_year": decay, "pool_other_versions": pool},
    }
    write_json(path, [known[k] for k in sorted(known)])
    return Settings(decay_per_year=decay, pool_other_versions=pool)


def read_json(path: Path) -> Any:
    import json

    return json.loads(path.read_text())


def chosen_settings(layout: Layout, retriever: str) -> Settings:
    rows = {r["retriever"]: r for r in read_json(layout.results / "tuning.json")}
    return Settings(**rows[retriever]["chosen"])


def stage_retrieval(layout: Layout, retriever: str) -> dict[str, Any]:
    """Score all arms on the frozen test questions and write one raw row per question and arm."""
    index = load_index(layout, retriever)
    questions = read_questions(layout, "test")
    settings = chosen_settings(layout, retriever)
    raw = layout.results / f"retrieval_{retriever}.jsonl"
    raw.unlink(missing_ok=True)
    by_arm: dict[str, list[Score]] = {}
    for arm in ARMS:
        by_arm[arm] = evaluate(index, questions, arm, settings)
        for q, s in zip(questions, by_arm[arm], strict=True):
            append_jsonl(
                raw,
                {
                    "arm": arm,
                    "qid": q.qid,
                    "fid": q.fid,
                    "lid": q.lid,
                    "kind": q.kind,
                    "group": q.group,
                    "style": q.style,
                    **s.as_dict(),
                },
            )
    parsed = [parse_time(q.text, index.corpus) for q in questions]
    parser_right = [
        t.kind == q.kind and (q.kind == "when" or t.release == q.asked_release)
        for q, t in zip(questions, parsed, strict=True)
    ]
    summary = {
        "retriever": index.embedder.name if index.embedder else "BM25 only",
        "test_questions": len(questions),
        "top_k": settings.top_k,
        "settings": {
            "decay_per_year": settings.decay_per_year,
            "pool_other_versions": settings.pool_other_versions,
        },
        "time_read_correctly": [sum(parser_right), len(parser_right)],
        "time_misread": [q.qid for q, ok in zip(questions, parser_right, strict=True) if not ok],
        "arms": {arm: summarise(questions, scores) for arm, scores in by_arm.items()},
        "interval_minus_filter": paired(questions, by_arm["interval"], by_arm["filter"]),
        "filter_minus_flat": paired(questions, by_arm["filter"], by_arm["flat"]),
        "index": index_size(index),
        **conditions(),
    }
    # Shown for information. The decay used in the main table was chosen on development questions.
    summary["recency_by_decay"] = {
        str(decay): {
            name: row["version_first"]
            for name, row in summarise(
                questions, evaluate(index, questions, "recency", Settings(decay_per_year=decay))
            ).items()
        }
        for decay in DECAYS
    }
    audit = layout.results / "label_audit.json"
    if audit.exists():
        flagged = {row["qid"] for row in read_json(audit)["flagged"]}
        keep = [i for i, q in enumerate(questions) if q.qid not in flagged]
        summary["without_flagged_questions"] = {
            "n": len(keep),
            "arms": {
                arm: summarise([questions[i] for i in keep], [scores[i] for i in keep])["all"]
                for arm, scores in by_arm.items()
            },
            "interval_minus_filter": paired(
                [questions[i] for i in keep],
                [by_arm["interval"][i] for i in keep],
                [by_arm["filter"][i] for i in keep],
            )["all"],
        }
    write_json(layout.results / f"retrieval_{retriever}.json", summary)
    return summary


SLICES: dict[str, Callable[[Question], bool]] = {
    "all": lambda q: True,
    "changed, now": lambda q: q.kind == "now" and q.group == "changed",
    "changed, past release": lambda q: q.kind == "at" and q.group == "changed",
    "changed, when": lambda q: q.kind == "when",
    "changed, when, both values named": lambda q: q.style == "values named",
    "changed, when, no value named": lambda q: q.style == "values not named",
    "never changed": lambda q: q.group == "stable",
    "never changed, now": lambda q: q.kind == "now" and q.group == "stable",
    "never changed, past release": lambda q: q.kind == "at" and q.group == "stable",
}


def summarise(questions: Sequence[Question], scores: Sequence[Score]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, keep in SLICES.items():
        rows = [(q, s) for q, s in zip(questions, scores, strict=True) if keep(q)]
        if not rows:
            continue
        clusters = [q.lid for q, _ in rows]
        out[name] = {"n": len(rows), "sections": len(set(clusters))}
        for measure in MEASURES:
            if measure.startswith("stale"):
                kept = [(q, s) for q, s in rows if q.kind != "when"]
            else:
                kept = rows
            if kept:
                values = [float(getattr(s, measure)) for _, s in kept]
                out[name][measure] = clustered(
                    values, [q.lid for q, _ in kept], share=measure != "tokens"
                ).as_dict()
    return out


def paired(questions: Sequence[Question], a: Sequence[Score], b: Sequence[Score]) -> dict[str, Any]:
    """Per-question differences between two arms on the same questions."""
    out: dict[str, Any] = {}
    for name, keep in SLICES.items():
        rows = [(q, x, y) for q, x, y in zip(questions, a, b, strict=True) if keep(q)]
        if not rows:
            continue
        out[name] = {
            measure: clustered(
                [float(getattr(x, measure)) - float(getattr(y, measure)) for _, x, y in rows],
                [q.lid for q, _, _ in rows],
            ).as_dict()
            for measure in ("section_any", "version_first", "version_any", "stale_first", "tokens")
        }
    return out


def index_size(index: TimeIndex) -> dict[str, int]:
    """Rows and characters each way of storing the history needs."""
    corpus = index.corpus
    per_release = [
        (len(v.text), sum(s.last - s.first + 1 for s in v.spans))
        for lineage in corpus.lineages
        for v in lineage.versions
    ]
    latest = [len(v.text) for v in index.versions if v.valid_at(corpus.latest)]
    return {
        "latest_rows": len(latest),
        "latest_characters": sum(latest),
        "one_copy_per_release_rows": sum(n for _, n in per_release),
        "one_copy_per_release_characters": sum(size * n for size, n in per_release),
        "distinct_wordings_rows": len(per_release),
        "distinct_wordings_characters": sum(size for size, _ in per_release),
        "change_records": len(index.changes),
    }
