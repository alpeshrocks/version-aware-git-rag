"""Splits Markdown into sections and sentences, and removes changes that are only cosmetic."""

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")
_FRONT = re.compile(r"\A---\n.*?\n---\n", re.S)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_LINK = re.compile(r"\[((?:[^\[\]]|\[[^\]]*\])*)\]\((?:[^()\s]|\([^()]*\))*(?:\s+\"[^\"]*\")?\)")
_REF_LINK = re.compile(r"\[([^\]]+)\]\[[^\]]*\]")
_BULLET = re.compile(r"^\s*(?:[*+-]|\d+[.)])\s+")
_EMPHASIS = re.compile(r"(?<![\w`*])(\*{1,3}|_{1,3})(?=\S)(.+?)(?<=\S)\1(?![\w`*])")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z`\"'(\[])")
_ABBREVIATION = re.compile(r"(?:\be\.g|\bi\.e|\betc|\bvs|\bcf|\bno)\.$", re.I)


@dataclass(frozen=True)
class RawSection:
    """One heading and the text under it, up to the next heading of any level."""

    path: str
    headings: tuple[str, ...]
    text: str


def plain(text: str) -> str:
    """Drop link targets and emphasis marks, which change often without changing a fact."""
    text = _REF_LINK.sub(r"\1", _LINK.sub(r"\1", text)).replace("\\", "")
    return _EMPHASIS.sub(r"\2", text)


def heading_key(heading: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", plain(heading).lower()))


def split_sections(path: str, markdown: str) -> list[RawSection]:
    body = _COMMENT.sub("", _FRONT.sub("", markdown.replace("\r\n", "\n")))
    title = path.rsplit("/", 1)[-1].rsplit(".", 1)[0].replace("-", " ")
    stack: list[tuple[int, str]] = []
    lines: list[str] = []
    out: list[RawSection] = []
    fenced = False

    def flush() -> None:
        text = "\n".join(lines).strip()
        if text:
            headings = tuple(h for _, h in stack) or (title,)
            out.append(RawSection(path, headings, text))
        lines.clear()

    for line in body.split("\n"):
        if _FENCE.match(line):
            fenced = not fenced
        match = None if fenced else _HEADING.match(line)
        if match:
            flush()
            level = len(match.group(1))
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, plain(match.group(2)).strip()))
        else:
            lines.append(line.rstrip())
    flush()
    return out


def canonical(text: str) -> str:
    """Text without link targets, emphasis or line wrapping; equal text is the same version."""
    return re.sub(r"\s+", " ", plain(text)).strip()


def blocks(text: str) -> list[str]:
    """Paragraphs, list items and fenced blocks, each on its own."""
    out: list[str] = []
    current: list[str] = []
    fenced = False

    def flush() -> None:
        if current:
            out.append("\n".join(current).strip())
            current.clear()

    for line in text.split("\n"):
        if _FENCE.match(line):
            if not fenced:
                flush()
            current.append(line)
            if fenced:
                flush()
            fenced = not fenced
        elif fenced:
            current.append(line)
        elif not line.strip():
            flush()
        else:
            if _BULLET.match(line) or line.lstrip().startswith("|"):
                flush()
            current.append(line)
    flush()
    return [block for block in out if block]


def sentences(text: str) -> list[str]:
    """Prose sentences with plain links; fenced code and tables are left out."""
    out: list[str] = []
    for block in blocks(text):
        if _FENCE.match(block) or block.startswith(("|", "<", "    ")):
            continue
        flat = canonical(_BULLET.sub("", block))
        pending = ""
        for piece in _SENTENCE_END.split(flat):
            pending = f"{pending} {piece}".strip()
            if not _ABBREVIATION.search(pending):
                out.append(pending)
                pending = ""
        if pending:
            out.append(pending)
    return [s for s in out if s]
