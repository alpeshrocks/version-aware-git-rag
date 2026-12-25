"""Reading time from a question, the five arms, and the ask command."""

from pathlib import Path

import numpy as np
import pytest

from rag_through_time.ask import answer, render
from rag_through_time.bm25 import BM25Index
from rag_through_time.cli import main
from rag_through_time.corpus import Corpus
from rag_through_time.embed import HashingEmbedder, cached_documents, find_model
from rag_through_time.search import ARMS, Arm, Settings, TimeIndex
from rag_through_time.timeparse import parse_time, without_time


@pytest.mark.parametrize(
    ("question", "kind", "release"),
    [
        ("What is the limit?", "now", 3),
        ("In Homebrew 1.1, what is the limit?", "at", 1),
        ("As of brew v2.0.7, what is the limit?", "at", 2),
        ("What is the limit in Homebrew 9.9?", "at", 3),
        ("What is the limit in Homebrew 0.1?", "at", 0),
        ("On 2023-10-01, what was the limit?", "at", 1),
        ("On 1 June 2024, what was the limit?", "at", 2),
        ("In March 2023, what was the limit?", "at", 0),
        ("Back in 2023, what was the limit?", "at", 1),
        ("Does the limit apply to Python 1.1?", "now", 3),
        ("Is macOS 10.15 supported?", "now", 3),
        ("When did the limit change?", "when", 3),
        ("Which Homebrew release changed the limit?", "when", 3),
        ("Since which release has the limit been replaced?", "when", 3),
        ("When should I raise the limit?", "now", 3),
        ("Which version of Python is needed?", "now", 3),
    ],
)
def test_time_reading(corpus: Corpus, question: str, kind: str, release: int) -> None:
    target = parse_time(question, corpus)
    assert (target.kind, target.release) == (kind, release)


def test_bare_versions_count_only_when_asked_for(corpus: Corpus) -> None:
    assert parse_time("In 1.1, what is the limit?", corpus).kind == "now"
    assert parse_time("In 1.1, what is the limit?", corpus, bare=True).release == 1


def test_the_time_phrase_is_not_searched_for(corpus: Corpus) -> None:
    for text in (
        "In Homebrew 1.1, what is the limit?",
        "what is the limit? I am using Homebrew 1.1.",
    ):
        assert without_time(text, parse_time(text, corpus)) == "what is the limit?"


def served_texts(index: TimeIndex, arm: Arm, question: str) -> list[str]:
    return [s.text for s in index.retrieve(question, arm, Settings())]


def test_latest_only_cannot_see_an_old_value(index: TimeIndex) -> None:
    texts = served_texts(index, "latest", "In Homebrew 1.0, what is the largest upload?")
    assert not any("50 MB" in t for t in texts)
    assert "2 GB" in texts[0]


def test_flat_serves_several_ages_of_the_same_section(index: TimeIndex) -> None:
    joined = "\n".join(served_texts(index, "flat", "What is the largest upload?"))
    assert "50 MB" in joined
    assert "2 GB" in joined


@pytest.mark.parametrize("arm", ["filter", "interval"])
@pytest.mark.parametrize(
    ("release", "value"), [("1.0", "50 MB"), ("1.1", "200 MB"), ("2.1", "2 GB")]
)
def test_time_aware_arms_serve_only_the_asked_release(
    index: TimeIndex, arm: Arm, release: str, value: str
) -> None:
    texts = served_texts(index, arm, f"In Homebrew {release}, what is the largest upload?")
    assert value in texts[0]
    assert sum("largest upload" in t for t in texts) == 1


def test_when_questions_get_change_records(index: TimeIndex) -> None:
    served = index.retrieve("When did the largest upload change?", "interval", Settings())
    change = served[0].change
    assert change is not None
    assert "largest upload" in change.added[0]
    assert "Changed in release" in served[0].text


def test_pooling_reaches_a_section_through_its_other_wording(index: TimeIndex) -> None:
    question = "In Homebrew 1.0, how do I use tidepool new?"
    pooled = index.retrieve(question, "interval", Settings(pool_other_versions=1.0))
    assert "tidepool init" in pooled[0].text


@pytest.mark.parametrize("arm", ARMS)
def test_every_arm_works_with_vectors_and_respects_top_k(corpus: Corpus, arm: Arm) -> None:
    index = TimeIndex(corpus, HashingEmbedder())
    for question in ("What is the largest upload?", "When did the largest upload change?"):
        assert 1 <= len(index.retrieve(question, arm, Settings(top_k=2))) <= 2


def test_strong_decay_prefers_the_newest_wording(index: TimeIndex) -> None:
    served = index.retrieve("largest upload", "recency", Settings(decay_per_year=5.0))
    assert "2 GB" in served[0].text


def test_answer_warns_about_other_releases(index: TimeIndex) -> None:
    result = answer(index, "In tidepool 1.1, what is the largest upload?", product="tidepool")
    assert result is not None
    assert "200 MB" in result.passage
    assert [(w.releases, w.newer) for w in result.warnings] == [("v1.0.0", False), ("v2.1.0", True)]
    assert "An older release says something different" in render(result)


def test_no_warning_for_a_statement_that_never_changed(index: TimeIndex) -> None:
    result = answer(index, "How many times is a failed job retried?")
    assert result is not None
    assert result.warnings == []


def test_no_match_gives_no_answer(index: TimeIndex) -> None:
    assert answer(index, "zebra quagga") is None


def test_ask_command_end_to_end(
    demo_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = [
        "ask",
        "In 1.0, what is the largest upload?",
        "--repo",
        str(demo_repo),
        "--cache",
        str(tmp_path),
    ]
    assert main(args) == 0
    first = capsys.readouterr().out
    assert "50 MB" in first
    assert "docs/Limits.md" in first
    assert main(args) == 0
    assert capsys.readouterr().out == first


def test_ask_reports_a_folder_that_is_not_a_repository(tmp_path: Path) -> None:
    assert main(["ask", "What?", "--repo", str(tmp_path), "--cache", str(tmp_path / "c")]) == 2


def test_demo_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["demo"]) == 0
    assert capsys.readouterr().out.count("Q: ") == 5


def test_bm25_prefers_the_rarer_word() -> None:
    index = BM25Index(["a", "b", "c"], ["upload upload limit", "upload speed", "upload zebra"])
    assert index.search("upload zebra", 1)[0][0] == "c"
    assert index.search("nothing", 3) == []


def test_vectors_are_cached_and_the_cache_follows_the_text(tmp_path: Path) -> None:
    embedder = HashingEmbedder()
    first = cached_documents(embedder, ["one", "two"], tmp_path)
    assert np.array_equal(first, cached_documents(embedder, ["one", "two"], tmp_path))
    cached_documents(embedder, ["one", "three"], tmp_path)
    assert len(list(tmp_path.glob("vectors-*.npy"))) == 2


def test_a_missing_model_is_reported_not_downloaded(tmp_path: Path) -> None:
    assert find_model([tmp_path]) is None
    assert main(["ask", "x?", "--repo", str(tmp_path), "--model-folder", str(tmp_path)]) == 2
