"""Scoring, intervals, grading of model answers and the frozen files."""

import hashlib
import json
from pathlib import Path

import pytest

from rag_through_time.bench import answers
from rag_through_time.bench.answers import build_prompt, excerpt, grade, states
from rag_through_time.bench.metrics import clustered, score, wilson
from rag_through_time.bench.questions import Question
from rag_through_time.bench.report import _replace
from rag_through_time.bench.stages import Layout, read_jsonl, write_json
from rag_through_time.corpus import Corpus, save
from rag_through_time.ollama import Ollama, OllamaError
from rag_through_time.search import Settings, TimeIndex
from rag_through_time.timeparse import parse_time

ROOT = Path(__file__).resolve().parents[1]


def size_question(corpus: Corpus, **changes: object) -> Question:
    lid = next(x.lid for x in corpus.lineages if "Upload size" in x.versions[0].headings)
    base: dict[str, object] = {
        "qid": "q",
        "fid": "f",
        "lid": lid,
        "split": "test",
        "kind": "at",
        "group": "changed",
        "text": "In Homebrew 1.0, what is the largest upload?",
        "style": "release",
        "asked_release": 0,
        "value": "50",
        "wrong_value": "200",
        "ok_first": 0,
        "ok_last": 0,
    }
    return Question.model_validate({**base, **changes})


def test_right_section_from_the_wrong_time_is_stale(index: TimeIndex) -> None:
    question = size_question(index.corpus)
    result = score(question, index.retrieve(question.text, "latest", Settings()))
    assert result.section_first
    assert result.stale_first
    assert not result.version_any


def test_right_version_is_not_stale(index: TimeIndex) -> None:
    question = size_question(index.corpus)
    result = score(question, index.retrieve(question.text, "interval", Settings()))
    assert result.version_first
    assert not result.stale_any
    assert result.tokens > 0


def test_when_needs_the_change_itself(index: TimeIndex) -> None:
    text = "When did the largest upload change from 50 to 200?"
    question = size_question(index.corpus, kind="when", text=text, change_release=1)
    assert score(question, index.retrieve(text, "interval", Settings())).version_any
    assert not score(question, index.retrieve(text, "latest", Settings())).version_any


def test_nothing_retrieved_scores_zero(corpus: Corpus) -> None:
    result = score(size_question(corpus), [])
    assert not any([result.section_any, result.version_any, result.stale_any, result.tokens])


def test_interval_is_wider_when_questions_share_a_section() -> None:
    values = [1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0]
    alone = clustered(values, [str(i) for i in range(8)])
    shared = clustered(values, ["a"] * 4 + ["b"] * 4)
    assert shared.high - shared.low > alone.high - alone.low
    assert alone.value == shared.value == 0.5


def test_a_perfect_score_still_has_an_interval() -> None:
    perfect = clustered([1.0] * 6, ["a", "a", "b", "b", "c", "c"], share=True)
    assert perfect.value == perfect.high == 1.0
    assert perfect.low == pytest.approx(wilson(3, 3).low)


def test_interval_edges() -> None:
    assert wilson(0, 10).low == 0.0
    assert wilson(10, 10).high == pytest.approx(1.0)
    with pytest.raises(ValueError, match="positive"):
        wilson(0, 0)
    with pytest.raises(ValueError, match="non-empty"):
        clustered([], [])


@pytest.mark.parametrize(
    ("value", "text", "expected"),
    [
        ("22.04", "It uses Ubuntu 22.04.", True),
        ("22.04", "It uses Ubuntu 22.04.1", False),
        ("`main`", "The `main` branch.", True),
        ("`main`", "The maintainer decides.", False),
        ("GitHub Packages", "On **GitHub Packages**, since then.", True),
        ("2", "It needs 12 of them", False),
    ],
)
def test_value_matching(value: str, text: str, expected: bool) -> None:
    assert states(value, text) is expected


def test_grades(corpus: Corpus) -> None:
    question = size_question(corpus)
    assert grade(corpus, question, "The largest upload is 50 MB.") == "right"
    assert grade(corpus, question, "The largest upload is 200 MB.") == "wrong time"
    assert grade(corpus, question, "not in the excerpts") == "wrong"
    when = size_question(corpus, kind="when", change_release=1)
    assert grade(corpus, when, "It changed in release 1.1.0.") == "right"
    assert grade(corpus, when, "It changed in release 2.1.0.") == "wrong"
    assert grade(corpus, when, "Either 1.1.0 or 2.1.0.") == "wrong"


def test_prompt_names_the_release_and_long_sections_are_cut(index: TimeIndex) -> None:
    question = "In Homebrew 1.0, what is the largest upload?"
    target = parse_time(question, index.corpus)
    served = index.retrieve(question, "interval", Settings())
    prompt = build_prompt(index.corpus, question, target, served)
    assert "about release v1.0.0" in prompt
    assert "Published in releases v1.0.0" in prompt
    long = served[0].__class__(
        served[0].lid, served[0].version, "[a]\n" + "filler words\n\n" * 400 + "largest upload"
    )
    cut = excerpt(long, question)
    assert len(cut) < 1700
    assert "largest upload" in cut


def test_only_a_local_model_server_is_accepted() -> None:
    with pytest.raises(OllamaError, match="this machine"):
        Ollama("m", "http://models.example.com:11434")


def test_a_stopped_model_server_is_an_error_not_a_wrong_answer() -> None:
    with pytest.raises(OllamaError, match="failed"):
        Ollama("m", "http://127.0.0.1:8744", timeout=1.0).chat("s", "u")


def test_report_replaces_only_between_its_markers() -> None:
    text = "a\n<!-- t:begin -->\nold\n<!-- t:end -->\nb"
    assert _replace(text, "t", "new") == "a\n<!-- t:begin -->\nnew\n<!-- t:end -->\nb"
    assert _replace("no markers", "t", "new") == "no markers"


def test_the_published_test_set_is_the_frozen_one() -> None:
    frozen = json.loads((ROOT / "results" / "frozen_testset.json").read_text())
    lines = (ROOT / "benchmark" / "questions.jsonl").read_text().splitlines(keepends=True)
    test = [line for line in lines if json.loads(line)["split"] == "test"]
    assert hashlib.sha256("".join(test).encode()).hexdigest() == frozen["sha256_test"]


def test_development_and_test_questions_share_no_section() -> None:
    lines = (ROOT / "benchmark" / "questions.jsonl").read_text().splitlines()
    rows = [json.loads(line) for line in lines]
    sides = {side: {r["lid"] for r in rows if r["split"] == side} for side in ("dev", "test")}
    assert not sides["dev"] & sides["test"]


class StandInModel:
    """Returns one fixed reply, so the answer stage can be tested without a model."""

    def __init__(self, model: str) -> None:
        self.model = model

    def chat(self, system: str, user: str, **_: object) -> tuple[str, dict[str, int]]:
        return "The largest upload is 50 MB.", {"prompt_tokens": len(user) // 4, "output_tokens": 8}


def test_answer_stage_writes_raw_rows_and_resumes(
    corpus: Corpus, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    layout = Layout(tmp_path)
    save(corpus, layout.corpus)
    write_json(
        layout.results / "tuning.json",
        [{"retriever": "bm25", "chosen": {"decay_per_year": 0.0, "pool_other_versions": 0.0}}],
    )
    questions = [
        size_question(corpus),
        size_question(corpus, qid="flagged"),
        size_question(corpus, qid="old", asked_release=1, value="200", wrong_value="50"),
    ]
    write_json(layout.results / "label_audit.json", {"flagged": [{"qid": "flagged"}]})
    layout.benchmark.mkdir()
    lines = "".join(q.model_dump_json() + "\n" for q in questions)
    (layout.benchmark / "questions.jsonl").write_text(lines)
    monkeypatch.setattr(answers, "Ollama", StandInModel)
    assert answers.stage_answers(layout, "bm25", "stand-in", 60.0) == 0
    rows = read_jsonl(layout.results / "answers.jsonl")
    # Both questions are about one section and one kind, so only one is used, once per setup.
    assert len(rows) == len(answers.ANSWER_ARMS)
    assert "flagged" not in {row["qid"] for row in rows}
    assert answers.stage_answers(layout, "bm25", "stand-in", 60.0) == 0
    assert len(read_jsonl(layout.results / "answers.jsonl")) == len(rows)
    summary = json.loads((layout.results / "answers.json").read_text())
    assert summary["arms"]["interval"]["n"] == 1
