"""The benchmark's file layout and its resumable stages."""

import json
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rag_through_time.bench.candidates import Fact, changed_facts, stable_facts, write_jsonl
from rag_through_time.bench.phrase import Phrased, phrase
from rag_through_time.corpus import Corpus, ingest, load, save
from rag_through_time.gitsource import GitRepo
from rag_through_time.ollama import Ollama

log = logging.getLogger(__name__)

HOMEBREW = Path("/opt/homebrew")
SINCE = (1, 0, 0)
STABLE_COUNT = 45
STABLE_FIRST = 24
SEED = 7


@dataclass(frozen=True)
class Layout:
    root: Path

    @property
    def data(self) -> Path:
        return self.root / ".data" / "homebrew"

    @property
    def corpus(self) -> Path:
        return self.data / "corpus.json"

    @property
    def results(self) -> Path:
        return self.root / "results"

    @property
    def benchmark(self) -> Path:
        return self.root / "benchmark"


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def conditions() -> dict[str, Any]:
    return {"load_average": [round(x, 2) for x in os.getloadavg()], "machine_shared": True}


def stage_ingest(layout: Layout, repo: Path = HOMEBREW) -> Corpus:
    started = time.monotonic()
    source = GitRepo(repo)
    corpus, events, manifest = ingest(source, "docs", "minor", SINCE)
    save(corpus, layout.corpus)
    copies = sum(
        len(x.versions) and sum(s.last - s.first + 1 for v in x.versions for s in v.spans)
        for x in corpus.lineages
    )
    manifest = {
        "source": "https://github.com/Homebrew/brew (BSD 2-Clause), local clone, read only",
        "head": source.head(),
        **manifest,
        "sections_followed": len(corpus.lineages),
        "distinct_section_texts": sum(len(x.versions) for x in corpus.lineages),
        "section_copies_if_each_release_is_stored": copies,
        "matched_by_content": len(events),
        "seconds": round(time.monotonic() - started, 1),
        **conditions(),
    }
    write_json(layout.results / "manifest.json", manifest)
    rows = [
        {
            "release": corpus.releases[e.release].name,
            "score": e.score,
            "lid": e.lid,
            "old": e.old,
            "new": e.new,
        }
        for e in events
        if e.score < 1.0
    ]
    write_json(layout.results / "section_matches.json", rows)
    return corpus


def stage_candidates(layout: Layout) -> list[Fact]:
    corpus = load(layout.corpus)
    facts = changed_facts(corpus) + stable_facts(corpus, STABLE_COUNT, SEED)
    layout.benchmark.mkdir(parents=True, exist_ok=True)
    (layout.benchmark / "facts.jsonl").write_text(write_jsonl(facts))
    return facts


def read_facts(layout: Layout) -> list[Fact]:
    return [Fact(**row) for row in read_jsonl(layout.benchmark / "facts.jsonl")]


def stage_phrase(layout: Layout, model: str, seconds: float) -> int:
    """Phrase the facts that have no question yet; stops early and can be run again."""
    path = layout.benchmark / "phrased.jsonl"
    done = {Phrased(**row).fid for row in read_jsonl(path)}
    client = Ollama(model)
    deadline = time.monotonic() + seconds
    pending = [fact for fact in read_facts(layout) if fact.fid not in done]
    # A first batch of never-changed facts leads, so that a run cut short still has both kinds.
    stable = [fact.fid for fact in read_facts(layout) if fact.kind == "stable"][:STABLE_FIRST]
    pending.sort(key=lambda fact: fact.fid not in stable)
    for count, fact in enumerate(pending):
        if time.monotonic() > deadline:
            return len(pending) - count
        append_jsonl(path, phrase(fact, client).model_dump())
    return 0
