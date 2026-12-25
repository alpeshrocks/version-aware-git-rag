"""Facts taken from diffs, the question filters, and the question builder."""

import pytest

from rag_through_time.bench.candidates import Fact, changed_facts
from rag_through_time.bench.phrase import Phrased, reject_reason
from rag_through_time.bench.questions import ask_at, build, split_of
from rag_through_time.corpus import Corpus
from rag_through_time.facts import changes, holds, is_real_change, stable, value_edit
from rag_through_time.timeparse import parse_time


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        (
            "We currently use Ubuntu 16.04 for bottling in core.",
            "We currently use Ubuntu 22.04 for bottling in core.",
            ("16.04", "22.04"),
        ),
        (
            "Bottles for our taps are uploaded to Bintray today.",
            "Bottles for our taps are uploaded to GitHub Packages today.",
            ("Bintray", "GitHub Packages"),
        ),
        # A reworded verb is not a fact.
        (
            "Show only the missing libraries and exit.",
            "List only the missing libraries and exit.",
            None,
        ),
        # Neither is a verb after an option name.
        (
            "`--test`: Show only missing libraries and then exit.",
            "`--test`: Display only missing libraries and then exit.",
            None,
        ),
        # Two values moved at once, so the question would be ambiguous.
        (
            "Python 3.8 and Ruby 2.6 are needed to run the tests here.",
            "Python 3.9 and Ruby 3.1 are needed to run the tests here.",
            None,
        ),
    ],
)
def test_value_edit(old: str, new: str, expected: tuple[str, str] | None) -> None:
    assert value_edit(old, new) == expected


@pytest.mark.parametrize(
    ("old", "new", "real"),
    [
        ("16.04", "22.04", True),
        ("Bintray", "GitHub Packages", True),
        ("`master`", "master", False),
        ("OS X", "OSX", False),
        ("`brew pull`", "`brew pull --bottle`", False),
        ("Licence", "License", False),
    ],
)
def test_style_edits_are_not_changes(old: str, new: str, real: bool) -> None:
    assert is_real_change(old, new) is real


def test_values_are_compared_by_whole_words() -> None:
    assert holds("10.11", "Needs macOS 10.11 or higher")
    assert not holds("10.1", "Needs macOS 10.11 or higher")


def test_changes_carry_the_full_range_of_each_value(corpus: Corpus) -> None:
    found = {(c.old, c.new): c for c in changes(corpus)}
    size = found[("50 MB", "200 MB")] if ("50 MB", "200 MB") in found else found[("50", "200")]
    assert (size.before.first, size.before.last, size.release, size.after.last) == (0, 0, 1, 2)


def test_short_lived_statements_are_not_called_stable(corpus: Corpus) -> None:
    assert list(stable(corpus)) == []


FACT = Fact(
    fid="c1",
    lid="s1",
    kind="changed",
    heading="Bottles > Creation",
    value="GitHub Packages",
    sentence="Bottles are uploaded to GitHub Packages.",
    first=2,
    last=3,
    old="Bintray",
    old_sentence="Bottles are uploaded to Bintray.",
    old_first=0,
    old_last=1,
    release=2,
)


@pytest.mark.parametrize(
    ("question", "topic", "real", "reason"),
    [
        ("Where are Homebrew bottles uploaded?", "the bottle host", True, ""),
        ("Where are Homebrew bottles uploaded?", "the bottle host", False, "mean the same"),
        ("Are bottles uploaded to GitHub Packages?", "the bottle host", True, "gives the answer"),
        ("Are bottles still uploaded to Bintray?", "the bottle host", True, "gives the answer"),
        (
            "Where are Homebrew bottles currently uploaded?",
            "the bottle host",
            True,
            "mentions time",
        ),
        ("Where does the parcel service leave things?", "the parcel place", True, "too little"),
        ("Where are these Homebrew bottles uploaded?", "the bottle host", True, "does not name"),
        ("Which example host has the bottles uploaded?", "the bottle host", True, "an example"),
        ("Bottles are uploaded somewhere online.", "the bottle host", True, "not one short"),
    ],
)
def test_question_filters(question: str, topic: str, real: bool, reason: str) -> None:
    phrased = Phrased(fid="c1", question=question, topic=topic, real_change=real)
    found = reject_reason(FACT, phrased)
    assert reason in found
    assert bool(found) == bool(reason)


def test_built_questions_have_labels_that_agree_with_their_text(corpus: Corpus) -> None:
    facts = changed_facts(corpus)
    phrased = {
        f.fid: Phrased(
            fid=f.fid, question="What is the limit?", topic="the limit", real_change=True
        )
        for f in facts
    }
    questions = build(corpus, facts, phrased, seed=1)
    assert {q.kind for q in questions} == {"now", "at", "when"}
    for q in questions:
        target = parse_time(q.text, corpus, "homebrew|brew")
        assert target.kind == q.kind
        if q.kind != "when":
            assert target.release == q.asked_release
            assert q.ok_first <= q.asked_release <= q.ok_last


@pytest.mark.parametrize("style", ["release", "patch", "short", "date"])
def test_every_way_of_naming_a_release_is_read_back(corpus: Corpus, style: str) -> None:
    for release in range(corpus.latest):
        text = ask_at(corpus, "What is the limit?", release, style)
        assert parse_time(text, corpus).release == release


def test_split_keeps_a_section_on_one_side() -> None:
    assert split_of("s00001") == split_of("s00001")
    assert {split_of(f"s{i:05d}") for i in range(50)} == {"dev", "test"}
