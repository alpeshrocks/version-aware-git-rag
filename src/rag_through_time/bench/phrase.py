"""Asks a local model to turn a statement into a natural question, then filters hard.

The model writes the wording only. The answer and the release range always come from git.
"""

import json
import re

from pydantic import BaseModel, ValidationError

from rag_through_time.bench.candidates import Fact
from rag_through_time.facts import holds
from rag_through_time.ollama import Ollama
from rag_through_time.tokenize import content_terms

SYSTEM = (
    "You write test questions about software documentation. You get one statement and the value "
    "to ask about. Write one short, natural question that a user would ask and whose answer is "
    "exactly that value. Name the subject clearly so that the question makes sense on its own. "
    "Never put the value, or the earlier value, in the question. Do not mention documentation, "
    "statements or time. Also give `topic`: a short noun phrase naming what the value is, without "
    "the value, such as 'the oldest supported macOS version'. If an earlier statement is given, "
    "set `real_change` to true only if the two statements give different information, and to false "
    "if they only differ in wording, spelling, formatting or an example's name."
)
SCHEMA = {
    "type": "object",
    "properties": {
        "real_change": {"type": "boolean"},
        "question": {"type": "string"},
        "topic": {"type": "string"},
    },
    "required": ["real_change", "question", "topic"],
}
_TIME_WORDS = re.compile(
    r"\b(current|currently|now|latest|today|previously|formerly|earlier)\b", re.I
)

_POINTING = re.compile(r"\b(this|these|those)\b", re.I)


class Phrased(BaseModel):
    fid: str
    question: str = ""
    topic: str = ""
    real_change: bool = False
    rejected: str = ""
    writer: str = ""


def prompt(fact: Fact) -> str:
    lines = [
        f"Page and section: {fact.heading}",
        f"Statement: {fact.sentence}",
        f"Value: {fact.value}",
    ]
    if fact.kind == "changed":
        lines += [f"Earlier statement: {fact.old_sentence}", f"Earlier value: {fact.old}"]
    return "\n".join(lines)


def _leaks(value: str, text: str) -> bool:
    bare = value.strip("` .").lower()
    return holds(value, text) or (
        len(bare) > 1 and re.search(rf"(?<!\w){re.escape(bare)}(?!\w)", text.lower()) is not None
    )


def reject_reason(fact: Fact, phrased: Phrased) -> str:
    """Why a question must be dropped, or an empty string. Every rule is mechanical."""
    question, topic = phrased.question, phrased.topic
    if fact.kind == "changed" and not phrased.real_change:
        return "model says the two wordings mean the same"
    if not question.endswith("?") or not 5 <= len(question.split()) <= 32:
        return "not one short question"
    if not 2 <= len(topic.split()) <= 14:
        return "topic is not a short phrase"
    for value in (fact.value, fact.old):
        if value and (_leaks(value, question) or _leaks(value, topic)):
            return "the question gives the answer away"
    if _TIME_WORDS.search(question + " " + topic):
        return "the question mentions time"
    if _POINTING.search(question):
        return "the question points at something it does not name"
    if re.search(r"\bexamples?\b", question, re.I):
        return "the question asks for an example, not a fact"
    context = set(content_terms(f"{fact.heading} {fact.sentence}"))
    if len(context & set(content_terms(question))) < 2:
        return "the question shares too little with its source"
    return ""


def phrase(fact: Fact, model: Ollama) -> Phrased:
    text, _ = model.chat(SYSTEM, prompt(fact), SCHEMA, max_tokens=120, context=2048)
    try:
        phrased = Phrased(fid=fact.fid, writer=model.model, **json.loads(text))
    except (json.JSONDecodeError, ValidationError, TypeError):
        return Phrased(
            fid=fact.fid, writer=model.model, rejected="the model did not return usable JSON"
        )
    phrased.question = phrased.question.strip()
    phrased.topic = phrased.topic.strip().rstrip(".?")
    phrased.rejected = reject_reason(fact, phrased)
    return phrased
