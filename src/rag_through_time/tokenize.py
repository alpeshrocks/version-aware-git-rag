"""Tokenisation for lexical retrieval over tool documentation.

Documentation is full of identifiers such as `--x-assign`, `opt_clean` and `$_DFF_P_`. Each
identifier is kept whole (lower-cased) and is also split into stemmed word parts, so a query can
match either the exact option name or the words inside it.
"""

import re
from functools import lru_cache

import py_rust_stemmers

_STEMMER = py_rust_stemmers.SnowballStemmer("english")
_WORD = re.compile(r"[A-Za-z0-9$]+(?:[_\-.][A-Za-z0-9$]+)*_?")
_PART = re.compile(r"[A-Za-z]+|[0-9]+")

STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "but",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "s",
        "such",
        "that",
        "the",
        "their",
        "then",
        "there",
        "these",
        "this",
        "to",
        "was",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "according",
        "given",
    }
)


@lru_cache(maxsize=65536)
def stem(word: str) -> str:
    return str(_STEMMER.stem_word(word))


def tokenize(text: str) -> list[str]:
    """Stemmed word parts plus whole compound identifiers; stop words are dropped."""
    tokens: list[str] = []
    for match in _WORD.finditer(text):
        raw = match.group(0).lower()
        parts = _PART.findall(raw)
        compound = len(parts) > 1 or raw.startswith("$")
        if compound:
            tokens.append(raw.strip("_-."))
        for part in parts:
            if part in STOPWORDS or (len(part) == 1 and not compound):
                continue
            tokens.append(part if part.isdigit() else stem(part))
    return tokens


def content_terms(text: str) -> list[str]:
    """Distinct tokens in first-seen order; used for overlap checks and query rewriting."""
    return list(dict.fromkeys(tokenize(text)))


def identifiers(text: str) -> list[str]:
    """Code-like names in a text: options, underscore or dollar identifiers, in first-seen order."""
    found: dict[str, None] = {}
    for match in re.finditer(
        r"(?<![\w$-])(--?[A-Za-z][\w-]*|\$?[A-Za-z]\w*_\w+|\$[A-Za-z_]\w*)", text
    ):
        found.setdefault(match.group(1).rstrip("-_."), None)
    return list(found)
