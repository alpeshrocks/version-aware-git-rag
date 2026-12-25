"""Writes results/RESULTS.md and the README tables from the raw results files."""

import json
from pathlib import Path
from typing import Any

from rag_through_time.bench.stages import Layout

NAMES = {
    "latest": "Newest docs only",
    "flat": "All versions, no time",
    "recency": "All versions, newer ranked higher",
    "filter": "Simple release filter",
    "interval": "Section history (this project)",
}


def _load(path: Path) -> Any:
    return json.loads(path.read_text())


def _pct(cell: dict[str, float]) -> str:
    return f"{cell['value']:.0%} ({max(0.0, cell['low']):.0%} to {min(1.0, cell['high']):.0%})"


def _points(cell: dict[str, float]) -> str:
    return f"{cell['value'] * 100:+.1f} ({cell['low'] * 100:+.1f} to {cell['high'] * 100:+.1f})"


def retrieval_table(summary: dict[str, Any], measure: str) -> str:
    slices = [s for s in summary["arms"]["flat"] if s not in {"never changed", "all"}]
    if measure.startswith("stale"):
        slices = [s for s in slices if "when" not in s]
    head = "| Setup | " + " | ".join(f"{s} (n={summary['arms']['flat'][s]['n']})" for s in slices)
    lines = [head + " |", "| --- |" + " --- |" * len(slices)]
    for arm, name in NAMES.items():
        cells = [_pct(summary["arms"][arm][s][measure]) for s in slices]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def headline_table(summary: dict[str, Any]) -> str:
    lines = [
        "| Setup | Right version in the top 5 | Right version first | "
        "First copy of the right section is from the wrong time | Tokens sent |",
        "| --- | --- | --- | --- | --- |",
    ]
    for arm, name in NAMES.items():
        row = summary["arms"][arm]["all"]
        lines.append(
            f"| {name} | {_pct(row['version_any'])} | {_pct(row['version_first'])} | "
            f"{_pct(row['stale_first'])} | {row['tokens']['value']:.0f} |"
        )
    return "\n".join(lines)


KINDS = {
    "changed, now": "What is true now",
    "changed, past release": "What was true in release X",
    "changed, when": "When did it change",
    "never changed": "Fact that never changed",
    "all": "All",
}


def kinds_table(summary: dict[str, Any], measure: str) -> str:
    """The README table: one measure by kind of question, with the context size."""
    first = summary["arms"]["flat"]
    heads = [f"{label} ({first[key]['n']})" for key, label in KINDS.items()]
    lines = [
        "| Setup | " + " | ".join(heads) + " | Tokens sent |",
        "| --- |" + " --- |" * (len(heads) + 1),
    ]
    for arm, name in NAMES.items():
        rows = summary["arms"][arm]
        cells = [f"{rows[key][measure]['value']:.0%}" for key in KINDS]
        tokens = f"{rows['all']['tokens']['value']:,.0f}"
        lines.append(f"| {name} | " + " | ".join(cells) + f" | {tokens} |")
    return "\n".join(lines)


def decay_table(summary: dict[str, Any]) -> str:
    """What a stronger preference for new wording gains and costs."""
    keys = [key for key in KINDS if key != "all"]
    lines = [
        "| Score lost per year of age | " + " | ".join(KINDS[key] for key in keys) + " |",
        "| --- |" + " --- |" * len(keys),
    ]
    for decay, rows in summary["recency_by_decay"].items():
        cells = [f"{rows[key]['value']:.0%}" for key in keys]
        lines.append(f"| {float(decay):.0%} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def difference_table(summary: dict[str, Any]) -> str:
    lines = [
        "| Questions | Right version in top 5 | Right version first | Wrong-time copy first |",
        "| --- | --- | --- | --- |",
    ]
    for name, row in summary["interval_minus_filter"].items():
        stale = "-" if "when" in name else _points(row["stale_first"])
        found, first = _points(row["version_any"]), _points(row["version_first"])
        lines.append(f"| {name} | {found} | {first} | {stale} |")
    return "\n".join(lines)


def answers_table(summary: dict[str, Any]) -> str:
    kinds = list(summary["arms"]["interval"]["by_kind"])
    lines = [
        "| Setup | Right | 95% interval | Gave a value from the wrong time | "
        + " | ".join(kinds)
        + " | Prompt tokens |",
        "| --- |" + " --- |" * (4 + len(kinds)),
    ]
    for arm, row in summary["arms"].items():
        cells = [f"{row['by_kind'][k][0]} of {row['by_kind'][k][1]}" for k in kinds]
        interval = row["right_interval"]
        lines.append(
            f"| {NAMES[arm]} | {row['right']} of {row['n']} | "
            f"{interval['low']:.0%} to {interval['high']:.0%} | {row['wrong_time']} | "
            + " | ".join(cells)
            + f" | {row['mean_prompt_tokens']:.0f} |"
        )
    return "\n".join(lines)


def _replace(text: str, name: str, body: str) -> str:
    start, end = f"<!-- {name}:begin -->", f"<!-- {name}:end -->"
    if start not in text or end not in text:
        return text
    return f"{text.split(start)[0]}{start}\n{body}\n{end}{text.split(end, 1)[1]}"


def stage_report(layout: Layout) -> None:
    results = layout.results
    parts = ["# Results", "", "`make report` writes every table from the files beside this one."]
    model = _load(results / "retrieval_model.json")
    for retriever in ("model", "hashing", "bm25"):
        path = results / f"retrieval_{retriever}.json"
        if not path.exists():
            continue
        summary = _load(path)
        parts += [
            "",
            f"## Retrieval with {summary['retriever']}",
            "",
            f"{summary['test_questions']} frozen test questions, top {summary['top_k']}. "
            "Percentages have 95% intervals from resampling sections.",
            "",
            headline_table(summary),
            "",
            "Right version in the top 5, by kind of question:",
            "",
            retrieval_table(summary, "version_any"),
            "",
            "Right version first, by kind of question:",
            "",
            retrieval_table(summary, "version_first"),
            "",
            "Right section in the top 5, in any version:",
            "",
            retrieval_table(summary, "section_any"),
            "",
            "First copy of the right section is from the wrong time:",
            "",
            retrieval_table(summary, "stale_first"),
            "",
            "Section history minus simple filter, in percentage points, same questions:",
            "",
            difference_table(summary),
            "",
            "Right version first when newer wording is ranked higher. For information only: the "
            "decay in the tables above was chosen on development questions.",
            "",
            decay_table(summary),
        ]
        clean = summary.get("without_flagged_questions")
        if clean:
            parts += [
                "",
                f"The same on the {clean['n']} questions the label check did not flag:",
                "",
                headline_table({"arms": {a: {"all": row} for a, row in clean["arms"].items()}}),
            ]
    answers = None
    if (results / "answers.json").exists():
        answers = _load(results / "answers.json")
        parts += ["", f"## Answers from {answers['model']}", "", answers_table(answers)]
    results.joinpath("RESULTS.md").write_text("\n".join(parts) + "\n")
    readme = layout.root / "README.md"
    text = readme.read_text()
    text = _replace(text, "kinds", kinds_table(model, "version_first"))
    if answers is not None:
        text = _replace(text, "answers", answers_table(answers))
    readme.write_text(text)
