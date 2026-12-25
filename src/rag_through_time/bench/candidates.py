"""Turns facts found in the history into candidate records for the question writer."""

import random
import re
from collections import Counter
from collections.abc import Iterable

from pydantic import BaseModel

from rag_through_time.corpus import Corpus
from rag_through_time.facts import Chain, Change, State, changes, stable

MAX_PER_VALUE_PAIR = 3
MAX_PER_SECTION = 3
_VALUE = re.compile(r"`[^`]+`|\b\d[\w.,:%-]*(?:\s(?:days?|hours?|minutes?|characters|formulae))?")


class Fact(BaseModel):
    """One statement with a value. `old` and `release` are empty when it never changed."""

    fid: str
    lid: str
    kind: str
    heading: str
    value: str
    sentence: str
    first: int
    last: int
    old: str = ""
    old_sentence: str = ""
    old_first: int = -1
    old_last: int = -1
    release: int = -1
    only_change: bool = True


def _heading(corpus: Corpus, lid: str) -> str:
    version = next(x for x in corpus.lineages if x.lid == lid).versions[-1]
    return " > ".join(version.headings[-2:])


def changed_facts(corpus: Corpus) -> list[Fact]:
    pairs: Counter[tuple[str, str]] = Counter()
    sections: Counter[str] = Counter()
    found: list[Change] = list(changes(corpus))
    per_chain = Counter((c.lid, c.before.text) for c in found) + Counter(
        (c.lid, c.after.text) for c in found
    )
    out: list[Fact] = []
    for change in found:
        pair = (change.old.strip("`").lower(), change.new.strip("`").lower())
        if pairs[pair] >= MAX_PER_VALUE_PAIR or sections[change.lid] >= MAX_PER_SECTION:
            continue
        pairs[pair] += 1
        sections[change.lid] += 1
        out.append(
            Fact(
                fid=f"c{len(out):03d}",
                lid=change.lid,
                kind="changed",
                heading=_heading(corpus, change.lid),
                value=change.new,
                sentence=change.after.text,
                first=change.after.first,
                last=change.after.last,
                old=change.old,
                old_sentence=change.before.text,
                old_first=change.before.first,
                old_last=change.before.last,
                release=change.release,
                only_change=per_chain[(change.lid, change.before.text)] == 1
                and per_chain[(change.lid, change.after.text)] == 1,
            )
        )
    return out


def stable_facts(corpus: Corpus, count: int, seed: int) -> list[Fact]:
    """A seeded sample of never-changed statements, at most one per section."""
    rng = random.Random(seed)
    pool: list[Chain] = list(stable(corpus))
    rng.shuffle(pool)
    out: list[Fact] = []
    used: set[str] = set()
    for chain in pool:
        state: State = chain.states[0]
        values = _VALUE.findall(state.text)
        if chain.lid in used or len(values) != 1 or len(values[0].strip("`")) < 2:
            continue
        used.add(chain.lid)
        out.append(
            Fact(
                fid=f"u{len(out):03d}",
                lid=chain.lid,
                kind="stable",
                heading=_heading(corpus, chain.lid),
                value=values[0],
                sentence=state.text,
                first=state.first,
                last=state.last,
            )
        )
        if len(out) == count:
            break
    return out


def write_jsonl(rows: Iterable[BaseModel]) -> str:
    return "".join(row.model_dump_json() + "\n" for row in rows)
