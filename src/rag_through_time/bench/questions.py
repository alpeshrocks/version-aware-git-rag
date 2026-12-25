"""Builds the final questions from phrased facts, splits them and freezes the test set."""

import hashlib
import random
from collections.abc import Iterable
from datetime import date

from pydantic import BaseModel

from rag_through_time.bench.candidates import Fact
from rag_through_time.bench.phrase import Phrased
from rag_through_time.corpus import Corpus
from rag_through_time.tokenize import content_terms

DEV_SHARE = 0.3
OPENING_WORDS = frozenset(
    {
        "What",
        "Which",
        "How",
        "Where",
        "Who",
        "When",
        "Why",
        "Is",
        "Are",
        "Does",
        "Do",
        "Can",
        "For",
        "In",
        "To",
        "At",
        "On",
        "If",
        "By",
        "With",
    }
)
STYLES = ("release", "patch", "short", "date")
_MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


class Question(BaseModel):
    """`ok_first` to `ok_last` are the releases in which the wanted value was published."""

    qid: str
    fid: str
    lid: str
    split: str
    kind: str
    group: str
    text: str
    style: str
    asked_release: int
    value: str
    wrong_value: str = ""
    ok_first: int
    ok_last: int
    change_release: int = -1
    writer: str = ""


def split_of(lid: str) -> str:
    """Split by section, so no test question shares its source section with development."""
    bucket = int(hashlib.sha256(f"split:{lid}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return "dev" if bucket < DEV_SHARE else "test"


def _lower(question: str) -> str:
    """Lower-case the first word unless it is code or a name."""
    if question.split()[0] in OPENING_WORDS:
        return question[0].lower() + question[1:]
    return question


def _dated(corpus: Corpus, release: int) -> str:
    """A day half way between this release and the next, spelled out."""
    start = date.fromisoformat(corpus.releases[release].date)
    end = date.fromisoformat(corpus.releases[release + 1].date)
    middle = start + (end - start) / 2
    return f"{middle.day} {_MONTHS[middle.month - 1]} {middle.year}"


def ask_at(corpus: Corpus, question: str, release: int, style: str) -> str:
    name = corpus.releases[release].name
    short = ".".join(name.split(".")[:2])
    if style == "release":
        return f"In Homebrew {short}, {_lower(question)}"
    if style == "patch":
        return f"{question} I am using Homebrew {name}."
    if style == "short":
        return f"As of brew {short}, {_lower(question)}"
    return f"On {_dated(corpus, release)}, {_lower(question)}"


def ask_when(phrased: Phrased, fact: Fact, name_values: bool) -> str:
    topic = phrased.topic
    first = topic.split()[0]
    if first in {"The", "A", "An"}:
        topic = topic[0].lower() + topic[1:]
    elif first.lower() not in {"the", "a", "an"}:
        topic = f"the {topic}"
    if name_values:
        return f"When did {topic} change from {fact.old} to {fact.value}?"
    return f"Which Homebrew release changed {topic}?"


def build(
    corpus: Corpus, facts: Iterable[Fact], phrased: dict[str, Phrased], seed: int
) -> list[Question]:
    rng = random.Random(seed)
    out: list[Question] = []
    asked = 0

    def add(fact: Fact, kind: str, text: str, **extra: object) -> None:
        payload = {
            "qid": f"{fact.fid}-{kind}",
            "fid": fact.fid,
            "lid": fact.lid,
            "split": split_of(fact.lid),
            "group": fact.kind,
            "text": text,
            "style": "plain",
            "asked_release": corpus.latest,
            "value": fact.value,
            "ok_first": fact.first,
            "ok_last": fact.last,
            "kind": kind.split("_")[0],
            "writer": phrased[fact.fid].writer,
        }
        out.append(Question.model_validate({**payload, **extra}))

    for position, fact in enumerate(facts):
        words = phrased.get(fact.fid)
        if words is None or words.rejected:
            continue
        if fact.last == corpus.latest:
            add(fact, "now", words.question, wrong_value=fact.old)
        if fact.kind == "changed":
            release = rng.randint(fact.old_first, fact.old_last)
            style = STYLES[asked % len(STYLES)]
            asked += 1
            add(
                fact,
                "at_old",
                ask_at(corpus, words.question, release, style),
                style=style,
                asked_release=release,
                value=fact.old,
                wrong_value=fact.value,
                ok_first=fact.old_first,
                ok_last=fact.old_last,
            )
            source = set(content_terms(f"{fact.heading} {fact.sentence}"))
            vague = len(source & set(content_terms(words.topic))) < 2
            name_values = vague or not fact.only_change or position % 2 == 0
            add(
                fact,
                "when",
                ask_when(words, fact, name_values),
                style="values named" if name_values else "values not named",
                wrong_value=fact.old,
                change_release=fact.release,
            )
        last_past = min(fact.last, corpus.latest - 1)
        if last_past >= fact.first and (fact.kind == "stable" or position % 3 == 0):
            release = rng.randint(fact.first, last_past)
            style = STYLES[asked % len(STYLES)]
            asked += 1
            add(
                fact,
                "at_new",
                ask_at(corpus, words.question, release, style),
                style=style,
                asked_release=release,
                wrong_value=fact.old,
            )
    return out


def digest(questions: Iterable[Question]) -> str:
    body = "".join(q.model_dump_json() + "\n" for q in questions)
    return hashlib.sha256(body.encode()).hexdigest()
