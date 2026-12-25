"""End-to-end check: a local model answers from the context each arm retrieved."""

import hashlib
import itertools
import json
import re
import time
from collections import defaultdict
from collections.abc import Sequence
from typing import Any

from rag_through_time.bench.metrics import is_right, wilson
from rag_through_time.bench.questions import Question
from rag_through_time.bench.run import chosen_settings, load_index, read_questions
from rag_through_time.bench.stages import Layout, append_jsonl, conditions, read_jsonl, write_json
from rag_through_time.corpus import Corpus, load
from rag_through_time.markdown import blocks, plain
from rag_through_time.ollama import Ollama
from rag_through_time.search import Arm, Served, Settings
from rag_through_time.timeparse import TimeTarget, parse_time
from rag_through_time.tokenize import content_terms

ANSWER_ARMS: tuple[Arm, ...] = ("flat", "filter", "interval")
PER_KIND = {"now changed": 10, "at changed": 12, "when changed": 10, "stable": 6}
SECTIONS = 3
MAX_CHARACTERS = 1600
SYSTEM = (
    "Answer the question using only the excerpts from the Homebrew documentation. Excerpts may "
    "come from different releases. Give the exact value in one short sentence. For a question "
    "about when something changed, answer with the release number. If the excerpts do not "
    "contain the answer, reply: not in the excerpts."
)


def pick(questions: Sequence[Question]) -> list[Question]:
    """A fixed subset: the first questions of each kind after ordering by a hash of the id."""
    groups: dict[str, list[Question]] = defaultdict(list)
    for q in sorted(questions, key=lambda q: hashlib.sha256(q.qid.encode()).hexdigest()):
        name = "stable" if q.group == "stable" else f"{q.kind} {q.group}"
        if len(groups[name]) < PER_KIND.get(name, 0) and all(x.lid != q.lid for x in groups[name]):
            groups[name].append(q)
    # Take the kinds in turn, so that a run cut short still covers all of them.
    rounds = itertools.zip_longest(*(groups[name] for name in PER_KIND))
    return [q for row in rounds for q in row if q is not None]


def unflagged(layout: Layout, questions: Sequence[Question]) -> list[Question]:
    """Leave out questions whose label was found wrong or unclear before anything was scored."""
    audit = layout.results / "label_audit.json"
    if not audit.exists():
        return list(questions)
    flagged = {row["qid"] for row in json.loads(audit.read_text())["flagged"]}
    return [q for q in questions if q.qid not in flagged]


def excerpt(served: Served, question: str) -> str:
    """The served text, or for a long section its header and the part closest to the question."""
    if len(served.text) <= MAX_CHARACTERS:
        return served.text
    head, body = served.text.split("\n", 1)
    if body.startswith("["):
        label, body = body.split("\n", 1)
        head = f"{head}\n{label}"
    wanted = set(content_terms(question))
    parts = blocks(body)
    best = sorted(range(len(parts)), key=lambda i: (-len(wanted & set(content_terms(parts[i]))), i))
    chosen: set[int] = set()
    used = len(head)
    for i in best:
        if used + len(parts[i]) + 1 <= MAX_CHARACTERS:
            chosen.add(i)
            used += len(parts[i]) + 1
    return "\n".join([head, *(parts[i] for i in sorted(chosen))])


def build_prompt(
    corpus: Corpus, question: str, target: TimeTarget, served: Sequence[Served]
) -> str:
    newest = corpus.releases[-1]
    lines = [f"The newest release is {newest.name} ({newest.date})."]
    if target.kind == "at":
        lines.append(f"The question is about release {corpus.releases[target.release].name}.")
    elif target.kind == "now":
        lines.append("The question is about the newest release.")
    parts = [f"Excerpt {i}\n{excerpt(s, question)}" for i, s in enumerate(served, start=1)]
    return "\n".join(lines) + "\n\n" + "\n\n".join(parts) + f"\n\nQuestion: {question}"


def _flat(text: str) -> str:
    return re.sub(r"[^a-z0-9./$_@+:<>-]+", " ", plain(text).lower().replace("`", " ")).strip(" .")


def states(value: str, answer: str) -> bool:
    """Whether an answer contains a value, ignoring case, quoting and spacing."""
    want, have = _flat(value), _flat(answer)
    return re.search(rf"(?<![\w.-]){re.escape(want)}(?![\w-]|\.\d)", have) is not None


def grade(corpus: Corpus, question: Question, answer: str) -> str:
    """`right`, `wrong time` when it states the value from another time, or `wrong`."""
    if question.kind == "when":
        major, minor, _ = corpus.releases[question.change_release].version
        short = f"{major}.{minor}"
        named = {
            ".".join(m.split(".")[:2]) for m in re.findall(r"(?<![\d.])\d+\.\d+(?:\.\d+)?", answer)
        }
        named -= {v for v in named if states(v, f"{question.value} {question.wrong_value}")}
        return "right" if named == {short} else "wrong"
    if states(question.value, answer):
        return "right"
    if question.wrong_value and states(question.wrong_value, answer):
        return "wrong time"
    return "wrong"


def stage_answers(layout: Layout, retriever: str, model: str, seconds: float) -> int:
    """Answer the subset with every arm; appends raw rows and can be resumed."""
    index = load_index(layout, retriever)
    chosen = chosen_settings(layout, retriever)
    settings = Settings(chosen.decay_per_year, chosen.pool_other_versions, SECTIONS)
    questions = pick(unflagged(layout, read_questions(layout, "test")))
    path = layout.results / "answers.jsonl"
    done = {(r["qid"], r["arm"]) for r in read_jsonl(path)}
    client = Ollama(model)
    deadline = time.monotonic() + seconds
    todo = [(q, arm) for q in questions for arm in ANSWER_ARMS if (q.qid, arm) not in done]
    for count, (q, arm) in enumerate(todo):
        if time.monotonic() > deadline:
            return len(todo) - count
        target = parse_time(q.text, index.corpus)
        served = index.retrieve(q.text, arm, settings, target)
        prompt = build_prompt(index.corpus, q.text, target, served)
        answer, usage = client.chat(SYSTEM, prompt, max_tokens=80, context=4096)
        append_jsonl(
            path,
            {
                "qid": q.qid,
                "lid": q.lid,
                "arm": arm,
                "kind": q.kind,
                "group": q.group,
                "question": q.text,
                "wanted": index.corpus.releases[q.change_release].name
                if q.kind == "when"
                else q.value,
                "other_time": q.wrong_value,
                "answer": answer.strip(),
                "grade": grade(index.corpus, q, answer),
                "evidence_served": any(is_right(q, s) for s in served),
                "model": model,
                **usage,
            },
        )
    stage_answer_summary(layout)
    return 0


def stage_answer_summary(layout: Layout) -> dict[str, Any]:
    corpus = load(layout.corpus)
    questions = {q.qid: q for q in read_questions(layout, "test")}
    rows = read_jsonl(layout.results / "answers.jsonl")
    answered: dict[str, int] = defaultdict(int)
    for row in rows:
        answered[row["qid"]] += 1
    rows = [row for row in rows if answered[row["qid"]] == len(ANSWER_ARMS)]
    out: dict[str, Any] = {"model": rows[0]["model"], "sections_per_prompt": SECTIONS, "arms": {}}
    for arm in ANSWER_ARMS:
        mine = [r for r in rows if r["arm"] == arm]
        grades = [grade(corpus, questions[r["qid"]], r["answer"]) for r in mine]
        by_kind: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for r, g in zip(mine, grades, strict=True):
            name = (
                "never changed"
                if r["group"] == "stable"
                else {
                    "now": "changed, now",
                    "at": "changed, past release",
                    "when": "changed, when",
                }[r["kind"]]
            )
            by_kind[name][0] += g == "right"
            by_kind[name][1] += 1
        right = grades.count("right")
        out["arms"][arm] = {
            "n": len(mine),
            "right": right,
            "right_interval": wilson(right, len(mine)).as_dict(),
            "wrong_time": grades.count("wrong time"),
            "by_kind": dict(by_kind),
            "mean_prompt_tokens": round(sum(r["prompt_tokens"] for r in mine) / len(mine), 1),
        }
    out.update(conditions())
    write_json(layout.results / "answers.json", out)
    return out
