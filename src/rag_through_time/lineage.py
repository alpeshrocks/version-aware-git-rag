"""Follows each section through the releases and records when each wording was valid.

A lineage is one section across its life. It holds a list of versions, and each version holds the
first and last release in which that wording was published. Renamed files and headings are
followed, so a question about an old release still reaches the section under its new name.
"""

import hashlib
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

from rag_through_time.markdown import RawSection, canonical, heading_key
from rag_through_time.tokenize import tokenize

MATCH_THRESHOLD = 0.45


@dataclass(frozen=True)
class Span:
    """An inclusive range of release positions."""

    first: int
    last: int

    def __contains__(self, release: object) -> bool:
        return isinstance(release, int) and self.first <= release <= self.last


@dataclass
class SectionVersion:
    """One wording of a section. The same wording can return, so it may have several spans."""

    uid: str
    path: str
    headings: tuple[str, ...]
    text: str
    spans: list[Span]

    @property
    def first(self) -> int:
        return self.spans[0].first

    @property
    def last(self) -> int:
        return self.spans[-1].last

    def valid_at(self, release: int) -> bool:
        return any(release in span for span in self.spans)


@dataclass
class Lineage:
    lid: str
    versions: list[SectionVersion] = field(default_factory=list)

    def at(self, release: int) -> SectionVersion | None:
        return next((v for v in self.versions if v.valid_at(release)), None)


@dataclass(frozen=True)
class MatchEvent:
    """A section matched by content rather than by name; kept so that matching can be checked."""

    release: int
    score: float
    old: str
    new: str
    lid: str


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _overlap(a: Counter[str], b: Counter[str]) -> float:
    total = sum(a.values()) + sum(b.values())
    return 2 * sum((a & b).values()) / total if total else 0.0


@dataclass
class _Node:
    section: RawSection
    text: str
    key: tuple[str, str, int]
    leaf: str
    words: Counter[str]
    head: Counter[str]


def _nodes(sections: Sequence[RawSection]) -> list[_Node]:
    seen: Counter[tuple[str, str]] = Counter()
    out = []
    for section in sections:
        name = (section.path, " > ".join(heading_key(h) for h in section.headings))
        out.append(
            _Node(
                section,
                canonical(section.text),
                (*name, seen[name]),
                heading_key(section.headings[-1]),
                Counter(tokenize(section.text)),
                Counter(tokenize(section.headings[-1])),
            )
        )
        seen[name] += 1
    return out


def _similarity(old: _Node, new: _Node) -> float:
    """Mostly shared wording, partly shared heading.

    Very short sections match by chance too easily, so they need near-identical wording, or both
    the wording and the heading to agree.
    """
    body = _overlap(old.words, new.words)
    head = _overlap(old.head, new.head)
    if min(sum(old.words.values()), sum(new.words.values())) < 8:
        return body if body >= 0.75 else min(body, head)
    return 0.75 * body + 0.25 * head


class LineageBuilder:
    """Feed releases oldest first with `add`; read the result from `lineages`."""

    def __init__(self, threshold: float = MATCH_THRESHOLD) -> None:
        self.threshold = threshold
        self.lineages: list[Lineage] = []
        self.events: list[MatchEvent] = []
        self._live: list[tuple[_Node, Lineage]] = []
        self._retired: dict[tuple[str, str, int], Lineage] = {}
        self._release = -1

    def add(self, sections: Sequence[RawSection], renames: dict[str, str] | None = None) -> None:
        self._release += 1
        renames = renames or {}
        nodes = _nodes(sections)
        pairs = self._match(nodes, renames)
        matched_old = {i for i, _ in pairs.values()}
        for i, (node, lineage) in enumerate(self._live):
            if i not in matched_old:
                self._retired[node.key] = lineage
        live: list[tuple[_Node, Lineage]] = []
        for j, node in enumerate(nodes):
            if j in pairs:
                lineage = self._live[pairs[j][0]][1]
            else:
                retired = self._retired.pop(node.key, None)
                lineage = retired if retired is not None else self._new_lineage()
            self._extend(lineage, node)
            live.append((node, lineage))
        self._live = live

    def _new_lineage(self) -> Lineage:
        lineage = Lineage(f"s{len(self.lineages):05d}")
        self.lineages.append(lineage)
        return lineage

    def _extend(self, lineage: Lineage, node: _Node) -> None:
        release = self._release
        section = node.section
        # Only the section's own heading counts: retitling a page does not change every section.
        uid = f"{lineage.lid}-{_digest(section.headings[-1] + node.text)}"
        for version in lineage.versions:
            if version.uid == uid:
                last = version.spans[-1]
                if last.last == release - 1:
                    version.spans[-1] = Span(last.first, release)
                else:
                    version.spans.append(Span(release, release))
                version.path, version.headings = section.path, section.headings
                return
        lineage.versions.append(
            SectionVersion(
                uid, section.path, section.headings, section.text, [Span(release, release)]
            )
        )

    def _match(self, nodes: list[_Node], renames: dict[str, str]) -> dict[int, tuple[int, float]]:
        """New position to (old position, score). Same name first, then best content match."""
        pairs: dict[int, tuple[int, float]] = {}
        by_key = {node.key: j for j, node in enumerate(nodes)}
        used: set[int] = set()
        for i, (old, _) in enumerate(self._live):
            path, name, count = old.key
            j = by_key.get((path, name, count), by_key.get((renames.get(path, ""), name, count)))
            if j is not None and j not in pairs:
                pairs[j] = (i, 1.0)
                used.add(i)
        free_old = [i for i in range(len(self._live)) if i not in used]
        free_new = [j for j in range(len(nodes)) if j not in pairs]
        scored = []
        # Same wording under the same heading settles most moves without comparing every pair.
        exact: dict[tuple[str, str], list[int]] = {}
        for j in free_new:
            exact.setdefault((nodes[j].leaf, nodes[j].text), []).append(j)
        settled: set[int] = set()
        for i in free_old:
            old = self._live[i][0]
            twins = exact.get((old.leaf, old.text), [])
            if len(twins) == 1 and twins[0] not in settled:
                scored.append((1.0, i, twins[0]))
                settled.add(twins[0])
        done = {i for _, i, _ in scored}
        for i in free_old:
            if i in done:
                continue
            old = self._live[i][0]
            home = {old.key[0], renames.get(old.key[0], old.key[0])}
            for j in free_new:
                if j in settled:
                    continue
                score = _similarity(old, nodes[j])
                # A section that moved to another file needs stronger evidence.
                needed = self.threshold if nodes[j].key[0] in home else self.threshold + 0.2
                if score >= needed:
                    scored.append((score, i, j))
        for score, i, j in sorted(scored, key=lambda row: (-row[0], row[1], row[2])):
            if i in used or j in pairs:
                continue
            pairs[j] = (i, score)
            used.add(i)
            old, lineage = self._live[i]
            self.events.append(
                MatchEvent(
                    self._release,
                    round(score, 3),
                    f"{old.key[0]} # {' > '.join(old.section.headings)}",
                    f"{nodes[j].key[0]} # {' > '.join(nodes[j].section.headings)}",
                    lineage.lid,
                )
            )
        return pairs
