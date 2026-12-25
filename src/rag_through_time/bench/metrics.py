"""Scores for one retrieved context, and intervals that respect questions sharing a fact."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from rag_through_time.bench.questions import Question
from rag_through_time.lineage import SectionVersion
from rag_through_time.search import Served, estimated_tokens


@dataclass(frozen=True)
class Score:
    section_first: bool
    section_any: bool
    version_first: bool
    version_any: bool
    stale_first: bool
    stale_any: bool
    tokens: int

    def as_dict(self) -> dict[str, float]:
        return {name: float(value) for name, value in self.__dict__.items()}


def carries_value(question: Question, version: SectionVersion) -> bool:
    """Whether this wording was published while the wanted value was."""
    return any(s.first <= question.ok_last and s.last >= question.ok_first for s in version.spans)


def is_right(question: Question, served: Served) -> bool:
    """The wanted value, or for "when" questions the wording that begins at the change."""
    if served.lid != question.lid:
        return False
    if question.kind != "when":
        return served.change is None and carries_value(question, served.version)
    if served.change is not None:
        return served.change.release == question.change_release
    return any(span.first == question.change_release for span in served.version.spans)


def score(question: Question, served: Sequence[Served]) -> Score:
    """`stale_first`: the first copy of the right section states a value from the wrong time."""
    own = [s for s in served if s.lid == question.lid]
    right = [is_right(question, s) for s in served]
    dated = question.kind != "when"
    return Score(
        section_first=bool(served) and served[0].lid == question.lid,
        section_any=bool(own),
        version_first=bool(right) and right[0],
        version_any=any(right),
        stale_first=dated and bool(own) and not is_right(question, own[0]),
        stale_any=dated and any(not is_right(question, s) for s in own),
        tokens=sum(estimated_tokens(s.text) for s in served),
    )


@dataclass(frozen=True)
class Interval:
    value: float
    low: float
    high: float

    def as_dict(self) -> dict[str, float]:
        return {k: round(v, 4) for k, v in self.__dict__.items()}


def clustered(
    values: Sequence[float],
    clusters: Sequence[str],
    resamples: int = 4000,
    seed: int = 0,
    share: bool = False,
) -> Interval:
    """Mean with a 95 % bootstrap interval that resamples whole sections, not single questions.

    Several questions come from one section, so treating them as independent would make the
    interval too narrow. With `share`, a result of exactly 0 or 1 gets a Wilson interval over the
    sections, because resampling identical values would claim there is no uncertainty at all.
    """
    if not values or len(values) != len(clusters):
        raise ValueError("values and clusters must be non-empty and of equal length")
    names = sorted(set(clusters))
    if share and set(values) in ({0.0}, {1.0}):
        return wilson(len(names) if values[0] else 0, len(names))
    position = {name: i for i, name in enumerate(names)}
    totals = np.zeros(len(names))
    counts = np.zeros(len(names))
    for value, cluster in zip(values, clusters, strict=True):
        totals[position[cluster]] += value
        counts[position[cluster]] += 1
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(names), size=(resamples, len(names)))
    means = totals[picks].sum(axis=1) / counts[picks].sum(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return Interval(float(np.mean(values)), float(low), float(high))


def wilson(successes: int, total: int) -> Interval:
    """95 % interval for a count, well behaved near 0 and 1."""
    if total <= 0:
        raise ValueError("total must be positive")
    z = 1.959964
    p = successes / total
    bottom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / bottom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / bottom
    return Interval(p, max(0.0, centre - half), min(1.0, centre + half))
