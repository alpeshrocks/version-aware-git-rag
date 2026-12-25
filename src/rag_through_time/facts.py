"""Finds statements whose value changed between releases, and statements that never changed.

Git supplies the labels. When one sentence of a section is edited and everything but a short value
stays the same, the old value was true up to that release and the new one from it onwards.
"""

import difflib
import re
from collections.abc import Iterator
from dataclasses import dataclass

from rag_through_time.corpus import Corpus
from rag_through_time.lineage import Lineage, SectionVersion
from rag_through_time.markdown import sentences

_TOKEN = re.compile(r"`[^`]+`|[A-Za-z0-9]+(?:[.\-_/'\u2019][A-Za-z0-9]+)*|\S")
_WORD = re.compile(r"[A-Za-z0-9]")
_PERSON = re.compile(r"@[A-Za-z]|\S+@\S+\.\S+")
_PLACEHOLDER = re.compile(r"foo|bar\b|example|sha256|[0-9a-f]{12,}", re.I)
_OPENERS = frozenset({":", ".", "!", "?", "("})
LINK_RATIO = 0.6
MAX_VALUE_TOKENS = 5
MIN_SHARED_TOKENS = 5
MIN_STABLE_RELEASES = 12


@dataclass(frozen=True)
class State:
    """One wording of a statement and the releases it was published in (inclusive)."""

    text: str
    first: int
    last: int


@dataclass(frozen=True)
class Chain:
    """One statement followed through its rewordings, oldest first."""

    lid: str
    states: tuple[State, ...]


@dataclass(frozen=True)
class Change:
    """A statement whose value moved from `old` to `new` in release `release`."""

    lid: str
    before: State
    after: State
    old: str
    new: str
    release: int


def tokens(sentence: str) -> list[str]:
    return _TOKEN.findall(sentence)


def _timeline(lineage: Lineage) -> list[tuple[int, int, SectionVersion]]:
    rows = [(span.first, span.last, v) for v in lineage.versions for span in v.spans]
    return sorted(rows, key=lambda row: row[0])


def _link(old: list[str], new: list[str]) -> dict[int, int]:
    """New sentence position to old one: identical first, then the most similar pair above a bar."""
    links: dict[int, int] = {}
    used: set[int] = set()
    for j, sentence in enumerate(new):
        for i, other in enumerate(old):
            if i not in used and other == sentence:
                links[j] = i
                used.add(i)
                break
    scored = []
    for j, sentence in enumerate(new):
        if j in links:
            continue
        right = tokens(sentence)
        for i, other in enumerate(old):
            if i in used:
                continue
            ratio = difflib.SequenceMatcher(None, tokens(other), right, autojunk=False).ratio()
            if ratio >= LINK_RATIO:
                scored.append((ratio, i, j))
    for _, i, j in sorted(scored, key=lambda row: (-row[0], row[1], row[2])):
        if i not in used and j not in links:
            links[j] = i
            used.add(i)
    return links


def chains(lineage: Lineage) -> list[Chain]:
    """Every statement of a section with all of its wordings."""
    done: list[list[State]] = []
    live: list[tuple[str, list[State]]] = []
    previous_last = -1
    for first, last, version in _timeline(lineage):
        current = sentences(version.text)
        adjacent = previous_last == first - 1
        links = _link([text for text, _ in live], current) if adjacent else {}
        carried = set(links.values())
        done.extend(states for i, (_, states) in enumerate(live) if i not in carried)
        fresh: list[tuple[str, list[State]]] = []
        for j, text in enumerate(current):
            states = live[links[j]][1] if j in links else []
            if states and states[-1].text == text:
                states[-1] = State(text, states[-1].first, last)
            else:
                states.append(State(text, first, last))
            fresh.append((text, states))
        live = fresh
        previous_last = last
    done.extend(states for _, states in live)
    return [Chain(lineage.lid, tuple(states)) for states in done]


def _is_value(words: list[str], at_start: bool) -> bool:
    """A number, a code span or a proper name, as opposed to a pronoun or a reworded verb."""
    for i, word in enumerate(words):
        if word.startswith("`") or any(c.isdigit() for c in word):
            return True
        inner_capital = any(c.isupper() for c in word[1:])
        if inner_capital or (word[:1].isupper() and not (at_start and i == 0)):
            return True
    return False


def value_edit(old: str, new: str) -> tuple[str, str] | None:
    """The replaced value when exactly one concrete value differs, otherwise None.

    Up to two other small edits are allowed as long as neither touches a value, because authors
    often tidy a sentence while they update it.
    """
    a, b = tokens(old), tokens(new)
    ops = [
        op
        for op in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
        if op[0] != "equal"
    ]
    if not ops or len(ops) > 3:
        return None
    found: list[tuple[str, str]] = []
    changed = 0
    for _, i1, i2, j1, j2 in ops:
        changed += i2 - i1
        left = _is_value(a[i1:i2], i1 == 0 or a[i1 - 1] in _OPENERS)
        right = _is_value(b[j1:j2], j1 == 0 or b[j1 - 1] in _OPENERS)
        if left and right and max(i2 - i1, j2 - j1) <= MAX_VALUE_TOKENS:
            found.append((" ".join(a[i1:i2]), " ".join(b[j1:j2])))
        elif left or right:
            return None
    if len(found) != 1 or len(a) - changed < MIN_SHARED_TOKENS:
        return None
    return found[0]


def _squash(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def is_real_change(old: str, new: str) -> bool:
    """Reject edits of style: case, spelling, word order, or words added around the same value."""
    a, b = _squash(old), _squash(new)
    if not a or not b or a in b or b in a or sorted(a) == sorted(b):
        return False
    if re.search(r"\d", old + new):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() < 0.75


def holds(value: str, sentence: str) -> bool:
    """Whether a sentence states a value, compared word by word so `10.1` is not in `10.11`."""
    want, have = tokens(value), tokens(sentence)
    return any(have[i : i + len(want)] == want for i in range(len(have) - len(want) + 1))


def _usable(sentence: str) -> bool:
    words = [t for t in tokens(sentence) if _WORD.search(t)]
    return (
        6 <= len(words) <= 45 and not _PERSON.search(sentence) and not _PLACEHOLDER.search(sentence)
    )


def _reach(states: tuple[State, ...], at: int, value: str, step: int) -> int:
    """Walk along the rewordings for as long as they keep stating the value."""
    while 0 <= at + step < len(states) and holds(value, states[at + step].text):
        at += step
    return at


def changes(corpus: Corpus) -> Iterator[Change]:
    """Value changes, with the full run of releases in which each value was published."""
    for lineage in corpus.lineages:
        for chain in chains(lineage):
            states = chain.states
            for i in range(len(states) - 1):
                before, after = states[i], states[i + 1]
                if not (_usable(before.text) and _usable(after.text)):
                    continue
                edit = value_edit(before.text, after.text)
                if edit is None or not is_real_change(*edit):
                    continue
                old, new = edit
                yield Change(
                    chain.lid,
                    State(before.text, states[_reach(states, i, old, -1)].first, before.last),
                    State(after.text, after.first, states[_reach(states, i + 1, new, 1)].last),
                    old,
                    new,
                    after.first,
                )


def stable(corpus: Corpus) -> Iterator[Chain]:
    """Statements with a concrete value, worded the same for many releases and still current."""
    for lineage in corpus.lineages:
        for chain in chains(lineage):
            state = chain.states[-1]
            if (
                len(chain.states) == 1
                and state.last == corpus.latest
                and state.last - state.first + 1 >= MIN_STABLE_RELEASES
                and _usable(state.text)
                and re.search(r"\d|`", state.text)
            ):
                yield chain
