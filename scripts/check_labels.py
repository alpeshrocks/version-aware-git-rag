"""Checks every label against the section texts, without using any retrieval code."""

import sys
from pathlib import Path

from rag_through_time.bench.metrics import carries_value
from rag_through_time.bench.run import read_questions
from rag_through_time.bench.stages import Layout, write_json
from rag_through_time.corpus import load
from rag_through_time.facts import holds
from rag_through_time.markdown import sentences


def main() -> None:
    layout = Layout(Path(__file__).resolve().parents[1])
    by_id = {x.lid: x for x in load(layout.corpus).lineages}
    right = missing = other = repeated = 0
    for question in read_questions(layout, "dev") + read_questions(layout, "test"):
        if question.kind == "when":
            continue
        for version in by_id[question.lid].versions:
            stated = any(holds(question.value, s) for s in sentences(version.text))
            if carries_value(question, version):
                right += 1
                missing += not stated
            else:
                other += 1
                repeated += stated
    summary = {
        "wordings_labelled_right": right,
        "of_those_without_the_value": missing,
        "wordings_labelled_wrong_time": other,
        "of_those_that_mention_the_value_anyway": repeated,
    }
    write_json(layout.results / "label_consistency.json", summary)
    sys.stdout.write(f"{summary}\n")


if __name__ == "__main__":
    main()
