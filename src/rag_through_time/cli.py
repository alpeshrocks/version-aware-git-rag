"""Command line: ask a repository a question, run the demo, or rebuild the benchmark."""

import argparse
import logging
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from rag_through_time import demo
from rag_through_time.ask import answer, open_corpus, render
from rag_through_time.embed import Embedder, LocalModelEmbedder, find_model
from rag_through_time.gitsource import GitError
from rag_through_time.search import TimeIndex

WRITER = "qwen2.5-coder:latest"
READER = "llama3.2:latest"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rtt", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    ask = commands.add_parser("ask", help="answer a question from a git repository's Markdown")
    ask.add_argument("question")
    ask.add_argument("--repo", type=Path, default=Path("."), help="a local git repository")
    ask.add_argument("--docs", default="", help="only read Markdown under this folder")
    ask.add_argument("--releases", choices=("minor", "major", "all"), default="minor")
    ask.add_argument(
        "--product", default="", help="name used before a version, default: folder name"
    )
    ask.add_argument("--cache", type=Path, default=Path(".data") / "ask")
    ask.add_argument("--model-folder", type=Path, help="folder that holds bge-small-en-v1.5")

    commands.add_parser("demo", help="ask five questions about a small invented project")

    bench = commands.add_parser("bench", help="rebuild one stage of the benchmark")
    bench.add_argument(
        "stage",
        choices=(
            "ingest",
            "candidates",
            "phrase",
            "freeze",
            "tune",
            "retrieval",
            "answers",
            "report",
        ),
    )
    bench.add_argument("--root", type=Path, default=Path("."))
    bench.add_argument("--retriever", choices=("model", "hashing", "bm25"), default="model")
    bench.add_argument("--llm", help=f"default: {WRITER} writes questions, {READER} answers")
    bench.add_argument("--seconds", type=float, default=400.0, help="stop early after this long")
    return parser


def _ask(args: argparse.Namespace) -> int:
    corpus = open_corpus(args.repo, args.cache, args.docs, args.releases)
    embedder: Embedder | None = None
    if args.model_folder is not None:
        folder = find_model([args.model_folder])
        if folder is None:
            print(f"no embedding model in {args.model_folder}", file=sys.stderr)
            return 2
        embedder = LocalModelEmbedder(folder)
    index = TimeIndex(corpus, embedder, args.cache)
    product = args.product or args.repo.resolve().name
    result = answer(index, args.question, product=product)
    if result is None:
        print("Nothing in the documentation matches this question.")
        return 1
    print(render(result))
    return 0


def _demo() -> int:
    with tempfile.TemporaryDirectory() as folder:
        repo = demo.create(Path(folder) / demo.PRODUCT)
        index = TimeIndex(open_corpus(repo, Path(folder) / "cache", "", "minor"))
        names = ", ".join(r.name for r in index.corpus.releases)
        print(f"An invented project, {demo.PRODUCT}, with releases {names}.\n")
        for question in demo.QUESTIONS:
            result = answer(index, question, product=demo.PRODUCT)
            print(f"Q: {question}")
            print(render(result) if result else "Nothing found.")
            print("-" * 78)
    return 0


def _bench(args: argparse.Namespace) -> int:
    from rag_through_time.bench import answers, report, run, stages

    layout = stages.Layout(args.root)
    left = 0
    if args.stage == "ingest":
        stages.stage_ingest(layout)
    elif args.stage == "candidates":
        stages.stage_candidates(layout)
    elif args.stage == "phrase":
        left = stages.stage_phrase(layout, args.llm or WRITER, args.seconds)
    elif args.stage == "freeze":
        run.stage_freeze(layout)
    elif args.stage == "tune":
        run.stage_tune(layout, args.retriever)
    elif args.stage == "retrieval":
        run.stage_retrieval(layout, args.retriever)
    elif args.stage == "answers":
        left = answers.stage_answers(layout, args.retriever, args.llm or READER, args.seconds)
        if not left:
            report.stage_report(layout)
    else:
        if (layout.results / "answers.jsonl").exists():
            answers.stage_answer_summary(layout)
        report.stage_report(layout)
    if left:
        print(f"stopped at the time limit with {left} items left; run the same command again")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    args = _parser().parse_args(argv)
    try:
        if args.command == "ask":
            return _ask(args)
        return _demo() if args.command == "demo" else _bench(args)
    except (GitError, ValueError, FileNotFoundError, FileExistsError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
