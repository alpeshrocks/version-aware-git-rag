"""Answers one question from any local repository: the source, its releases, and what differs."""

import json
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from rag_through_time.corpus import Corpus, ingest, load, save
from rag_through_time.facts import tokens
from rag_through_time.gitsource import GitRepo
from rag_through_time.lineage import SectionVersion
from rag_through_time.markdown import blocks, canonical, sentences
from rag_through_time.search import Served, Settings, TimeIndex
from rag_through_time.timeparse import TimeTarget, parse_time, without_time
from rag_through_time.tokenize import content_terms

log = logging.getLogger(__name__)
CACHE_FORMAT = 1


@dataclass(frozen=True)
class OtherWording:
    """Another release worded the answering statement differently."""

    releases: str
    text: str
    newer: bool


@dataclass(frozen=True)
class Answer:
    question: str
    kind: str
    release: str
    path: str
    heading: str
    valid: str
    passage: str
    warnings: list[OtherWording] = field(default_factory=list)
    changes: list[str] = field(default_factory=list)
    also: list[str] = field(default_factory=list)


def open_corpus(repo: Path, cache: Path, prefix: str, mode: str) -> Corpus:
    """Build the corpus, or reuse the cached one while the repository's head is unchanged."""
    source = GitRepo(repo)
    key = {"head": source.head(), "prefix": prefix, "mode": mode, "format": CACHE_FORMAT}
    name = re.sub(r"[^A-Za-z0-9]+", "-", str(repo.resolve())).strip("-")
    data, meta = cache / f"{name}.json", cache / f"{name}.meta.json"
    if data.exists() and meta.exists() and json.loads(meta.read_text()) == key:
        return load(data)
    log.info("indexing the history of %s", repo)
    corpus, _, _ = ingest(source, prefix, mode)
    save(corpus, data)
    meta.write_text(json.dumps(key))
    return corpus


def _best(question: str, candidates: Sequence[str], index: TimeIndex) -> str:
    """The candidate sharing the rarest words with the question."""
    wanted = content_terms(question)

    def value(text: str) -> float:
        have = set(content_terms(text))
        return sum(index.bm25.rarity(term) for term in wanted if term in have)

    return max(candidates, key=value) if candidates else ""


def _closest(sentence: str, others: Sequence[str]) -> str:
    """The other wording of the same statement, or nothing when it has no clear counterpart."""
    left = set(tokens(sentence.lower()))

    def overlap(text: str) -> float:
        right = set(tokens(text.lower()))
        return 2 * len(left & right) / (len(left) + len(right)) if left or right else 0.0

    best = max(others, key=overlap, default="")
    return best if best and overlap(best) >= 0.6 else ""


def differing(index: TimeIndex, served: Served, sentence: str, release: int) -> list[OtherWording]:
    """Earlier and later wordings of the statement that answers the question."""
    found: dict[str, list[SectionVersion]] = {}
    for version in index.by_lid[served.lid].versions:
        if version.uid == served.version.uid:
            continue
        other = _closest(sentence, sentences(version.text))
        if other and canonical(other) != canonical(sentence):
            found.setdefault(other, []).append(version)
    out = []
    for text, versions in found.items():
        first = min(v.first for v in versions)
        last = max(v.last for v in versions)
        names = index.corpus.releases
        span = names[first].name if first == last else f"{names[first].name} to {names[last].name}"
        out.append((first, OtherWording(span, text, newer=first > release)))
    return [w for _, w in sorted(out, key=lambda row: row[0])]


def answer(
    index: TimeIndex,
    question: str,
    settings: Settings | None = None,
    product: str = "",
) -> Answer | None:
    settings = settings or Settings()
    target: TimeTarget = parse_time(question, index.corpus, product, bare=True)
    served = index.retrieve(question, "interval", settings, target)
    if not served:
        return None
    top = served[0]
    bare = without_time(question, target)
    heading = " > ".join(top.version.headings)
    also = list(
        dict.fromkeys(
            f"{s.version.path} | {s.version.headings[-1]}" for s in served[1:] if s.lid != top.lid
        )
    )[:2]
    if top.change is not None:
        related = [s.change for s in served if s.change is not None and s.lid == top.lid]
        lines = []
        for change in related:
            old = _best(bare, change.removed, index)
            new = _closest(old, change.added) if old else _best(bare, change.added, index)
            name = index.corpus.releases[change.release]
            lines.append(
                f"{name.name} ({name.date}): {old or '(not stated)'}  ->  {new or '(removed)'}"
            )
        release = index.corpus.releases[top.change.release]
        return Answer(
            question,
            "when",
            release.name,
            top.version.path,
            heading,
            index.corpus.label(top.version),
            top.text,
            changes=lines,
            also=also,
        )
    prose = sentences(top.version.text)
    sentence = _best(bare, prose, index)
    passage = sentence or _best(bare, blocks(top.version.text), index)
    return Answer(
        question,
        target.kind,
        index.corpus.releases[target.release].name,
        top.version.path,
        heading,
        index.corpus.label(top.version),
        passage,
        warnings=differing(index, top, sentence, target.release) if sentence else [],
        also=also,
    )


def render(result: Answer) -> str:
    also = ["", "Also close: " + "; ".join(result.also)] if result.also else []
    if result.kind == "when":
        first, *rest = result.changes
        lines = [f"Changed in release {first}"]
        if rest:
            lines += ["", "Other changes to the same section:", *(f"  {line}" for line in rest)]
        lines += ["", f"Source:   {result.path} | {result.heading}"]
        return "\n".join([*lines, *also])
    lines = [
        result.passage,
        "",
        f"Source:   {result.path} | {result.heading}",
        f"Release:  {result.release}",
        f"This section text holds for: {result.valid}",
    ]
    for warning in result.warnings:
        side = "A newer" if warning.newer else "An older"
        lines += ["", f"Warning: {side} release says something different ({warning.releases}):"]
        lines.append(f"  {warning.text}")
    return "\n".join([*lines, *also])
