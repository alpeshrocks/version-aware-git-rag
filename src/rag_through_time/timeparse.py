"""Reads what moment a question is about: now, a release, a date, or "when did this change".

Every arm of the benchmark uses this same reader, so a difference between arms comes from the
index and never from a better parser.
"""

import re
from dataclasses import dataclass
from datetime import date
from typing import Literal

from rag_through_time.corpus import Corpus

Kind = Literal["now", "at", "when"]

_MONTHS = {
    name: number
    for number, names in enumerate(
        (
            "january jan",
            "february feb",
            "march mar",
            "april apr",
            "may",
            "june jun",
            "july jul",
            "august aug",
            "september sep sept",
            "october oct",
            "november nov",
            "december dec",
        ),
        start=1,
    )
    for name in names.split()
}
_MONTH = "|".join(sorted(_MONTHS, key=len, reverse=True))
_WHEN = re.compile(
    r"\bsince when\b|\bwhen (?:did|was|were)\b"
    r"|\b(?:which|what) (?:\w+ )?(?:release|version)s? "
    r"(?:changed|introduced|replaced|renamed|switched|moved|dropped|updated)\b"
    r"|\b(?:in|since|from) (?:which|what) (?:\w+ )?(?:release|version)\b"
    r"[^?]*\b(?:chang|introduc|replac|renam|switch|mov|becom|drop|updat)",
    re.I,
)
_ISO = re.compile(r"\b((?:19|20)\d\d)-(\d\d)-(\d\d)\b")
_DAY = re.compile(rf"\b(\d{{1,2}}) ({_MONTH})\.? ((?:19|20)\d\d)\b", re.I)
_MONTH_YEAR = re.compile(rf"\b({_MONTH})\.? ((?:19|20)\d\d)\b", re.I)
_YEAR = re.compile(r"\b(?:in|during|back in) ((?:19|20)\d\d)\b", re.I)


@dataclass(frozen=True)
class TimeTarget:
    """`release` is a position in the corpus. `asked` is the wording that settled it, if any."""

    kind: Kind
    release: int
    asked: str = ""


def _release_for_version(corpus: Corpus, version: tuple[int, int, int]) -> int:
    """The newest indexed release that is not newer than the version asked about."""
    found = [i for i, r in enumerate(corpus.releases) if r.version <= version]
    return found[-1] if found else 0


def _release_for_date(corpus: Corpus, day: str) -> int:
    found = [i for i, r in enumerate(corpus.releases) if r.date <= day]
    return found[-1] if found else 0


def _version_pattern(product: str, bare: bool) -> re.Pattern[str]:
    names = [re.escape(n) for n in (*product.lower().split("|"), "release") if n]
    if bare:
        names += ["version", "in", "as of", "on", "using"]
    return re.compile(
        rf"\b(?:{'|'.join(names)})(?: (?:version|release))? v?(\d+)\.(\d+)(?:\.(\d+))?(?![\w.]*\d)",
        re.I,
    )


def parse_time(
    question: str, corpus: Corpus, product: str = "homebrew|brew", bare: bool = False
) -> TimeTarget:
    """A version only counts next to the product's name, so "Python 3.9" is not a release.

    With `bare`, "in 3.2" and "as of 3.2" count as well.
    """
    if _WHEN.search(question):
        return TimeTarget("when", corpus.latest)
    match = _version_pattern(product, bare).search(question)
    if match:
        major, minor, patch = match.groups()
        # "4.3" means the whole 4.3 line, whose first release is the one that is indexed.
        version = (int(major), int(minor), int(patch or 0))
        return TimeTarget("at", _release_for_version(corpus, version), match.group(0))
    match = _ISO.search(question)
    if match:
        return TimeTarget("at", _release_for_date(corpus, match.group(0)), match.group(0))
    match = _DAY.search(question)
    if match:
        day = date(int(match[3]), _MONTHS[match[2].lower()], min(int(match[1]), 28)).isoformat()
        return TimeTarget("at", _release_for_date(corpus, day), match.group(0))
    match = _MONTH_YEAR.search(question)
    if match:
        day = f"{match[2]}-{_MONTHS[match[1].lower()]:02d}-31"
        return TimeTarget("at", _release_for_date(corpus, day), match.group(0))
    match = _YEAR.search(question)
    if match:
        return TimeTarget("at", _release_for_date(corpus, f"{match[1]}-12-31"), match.group(0))
    return TimeTarget("now", corpus.latest)


def without_time(question: str, target: TimeTarget) -> str:
    """The question with its time phrase removed, so the phrase does not act as search terms."""
    if not target.asked:
        return question
    phrase = re.escape(target.asked)
    bare = re.sub(
        rf"(?:\b(?:in|as of|on|with|using|i am (?:using|on)) )?{phrase}[,.]?",
        " ",
        question,
        flags=re.I,
    )
    return re.sub(r"\s+", " ", bare).strip() or question
