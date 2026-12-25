"""Checks against the real Homebrew history; skipped when a full clone is not present."""

import json
from pathlib import Path

import pytest

from rag_through_time.gitsource import GitError, GitRepo, pick_releases

HOMEBREW = Path("/opt/homebrew")
ROOT = Path(__file__).resolve().parents[1]


def _tags() -> int:
    try:
        return len(GitRepo(HOMEBREW).tags())
    except (GitError, FileNotFoundError):
        return 0


pytestmark = [
    pytest.mark.homebrew,
    pytest.mark.skipif(_tags() < 500, reason="no full Homebrew clone at /opt/homebrew"),
]


def test_manifest_still_matches_the_history() -> None:
    manifest = json.loads((ROOT / "results" / "manifest.json").read_text())
    known = {t.name: t.commit for t in GitRepo(HOMEBREW).tags()}
    for row in manifest["releases"]:
        assert known[row["release"]] == row["commit"]


def test_release_selection_covers_every_minor_line() -> None:
    tags = [t for t in GitRepo(HOMEBREW).tags() if t.version >= (1, 0, 0)]
    picked = pick_releases(tags)
    assert picked[0].name == "1.0.0"
    assert {t.version[:2] for t in picked} == {t.version[:2] for t in tags}
