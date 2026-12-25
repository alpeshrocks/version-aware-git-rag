"""Prints a seeded sample of low-score section matches so that a reader can check them."""

import json
import random
import sys
from pathlib import Path

from rag_through_time.corpus import load

ROOT = Path(__file__).resolve().parents[1]


def main(seed: int = 11, size: int = 40, below: float = 0.8) -> None:
    corpus = load(ROOT / ".data" / "homebrew" / "corpus.json")
    rows = json.loads((ROOT / "results" / "section_matches.json").read_text())
    names = [r.name for r in corpus.releases]
    by_id = {x.lid: x for x in corpus.lineages}
    low = [row for row in rows if row["score"] < below]
    random.seed(seed)
    for number, row in enumerate(random.sample(low, size)):
        release = names.index(row["release"])
        before, after = (by_id[row["lid"]].at(r) for r in (release - 1, release))
        sys.stdout.write(f"-- {number} score {row['score']} release {row['release']}\n")
        for label, name, version in (("old", row["old"], before), ("new", row["new"], after)):
            text = " ".join(version.text.split())[:200] if version else ""
            sys.stdout.write(f"  {label}: {name[-100:]}\n       {text}\n")


if __name__ == "__main__":
    main()
