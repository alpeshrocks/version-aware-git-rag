"""Git access, section splitting and following sections through releases."""

from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from rag_through_time.corpus import Corpus, ingest, load, save
from rag_through_time.gitsource import GitError, GitRepo, Tag, pick_releases
from rag_through_time.lineage import LineageBuilder, Span
from rag_through_time.markdown import RawSection, blocks, canonical, sentences, split_sections


def section(text: str, heading: str = "Limits", path: str = "a.md") -> RawSection:
    return RawSection(path, (heading,), text)


LONG = "Upload files with the push command and wait for the server to confirm every part of it."


@pytest.mark.parametrize("command", ["checkout", "fetch", "gc", "config", "status", "commit"])
def test_only_four_reading_git_commands_are_allowed(demo_repo: Path, command: str) -> None:
    with pytest.raises(GitError, match="not a permitted"):
        GitRepo(demo_repo).run(command)


def test_indexing_leaves_the_repository_untouched(demo_repo: Path) -> None:
    def snapshot() -> dict[str, int]:
        return {str(p): p.stat().st_mtime_ns for p in demo_repo.rglob("*") if p.is_file()}

    before = snapshot()
    ingest(GitRepo(demo_repo))
    assert snapshot() == before


def test_tags_are_sorted_by_version_not_by_name() -> None:
    tags = [
        Tag(f"v{a}.{b}.{c}", "", "", (a, b, c))
        for a, b, c in [(1, 9, 0), (1, 10, 0), (1, 10, 3), (2, 0, 0), (2, 0, 1)]
    ]
    assert [t.name for t in pick_releases(tags)] == ["v1.9.0", "v1.10.0", "v2.0.0", "v2.0.1"]
    assert [t.name for t in pick_releases(tags, "major")] == ["v1.9.0", "v2.0.0", "v2.0.1"]
    assert pick_releases(tags, "all") == tags


def test_unknown_release_selection_is_an_error() -> None:
    tags = [Tag(str(i), "", "", (i, 0, 0)) for i in range(3)]
    with pytest.raises(ValueError, match="unknown release selection"):
        pick_releases(tags, "weekly")


def test_headings_inside_code_blocks_do_not_start_a_section() -> None:
    found = split_sections("Guide.md", "# A\n\ntext\n\n```sh\n# not a heading\n```\n\n## B\n\nmore")
    assert [s.headings for s in found] == [("A",), ("A", "B")]
    assert "# not a heading" in found[0].text


def test_front_matter_and_link_targets_do_not_make_a_new_version() -> None:
    old = split_sections("a.md", "---\nreviewed: 2024\n---\n# A\n\nSee [the docs](x.md) for more.")
    new = split_sections("a.md", "---\nreviewed: 2025\n---\n# A\n\nSee [the docs](y.md)\nfor more.")
    assert canonical(old[0].text) == canonical(new[0].text)


def test_sentences_skip_code_and_keep_abbreviations() -> None:
    text = "Use a tool, e.g. Git. Then stop.\n\n```\ncode. here.\n```\n\n- One item.\n- Two items."
    assert sentences(text) == ["Use a tool, e.g. Git.", "Then stop.", "One item.", "Two items."]


@given(st.text(alphabet="ab #`~\n-|.*", max_size=300))
def test_splitting_never_loses_a_word(text: str) -> None:
    kept = " ".join(b for s in split_sections("a.md", text) for b in blocks(s.text))
    headings = " ".join(h for s in split_sections("a.md", text) for h in s.headings)
    lost = [w for w in text.split() if w.isalpha() and w not in kept and w not in headings]
    # A heading with no text under it is not a section, so only its own words may go missing.
    lines = [line for line in text.split("\n") if line.startswith("#")]
    assert all(any(w in line for line in lines) for w in lost)


def test_unchanged_text_extends_one_version() -> None:
    builder = LineageBuilder()
    for _ in range(3):
        builder.add([section(LONG)])
    assert [v.spans for v in builder.lineages[0].versions] == [[Span(0, 2)]]


def test_a_renamed_heading_stays_in_the_same_lineage() -> None:
    builder = LineageBuilder()
    builder.add([section(LONG, "Uploading")])
    builder.add([section(LONG + " Retry on failure.", "Send files")])
    assert len(builder.lineages) == 1
    assert len(builder.events) == 1


def test_a_renamed_file_is_followed_through_git(corpus: Corpus) -> None:
    lineage = next(x for x in corpus.lineages if "Requirements" in x.versions[0].headings)
    assert [v.path for v in lineage.versions] == ["docs/Setup.md", "docs/Getting-Started.md"]


def test_unrelated_text_starts_a_new_lineage() -> None:
    builder = LineageBuilder()
    builder.add([section(LONG, "Uploading")])
    builder.add(
        [section("Colours follow the theme of your terminal unless you turn them off.", "Themes")]
    )
    assert len(builder.lineages) == 2


def test_wording_that_returns_gets_a_second_span() -> None:
    builder = LineageBuilder()
    for text in (LONG, LONG + " Twice.", LONG):
        builder.add([section(text)])
    first = builder.lineages[0].versions[0]
    assert first.spans == [Span(0, 0), Span(2, 2)]
    assert first.valid_at(2)
    assert not first.valid_at(1)


def test_a_section_that_disappears_and_returns_keeps_its_lineage() -> None:
    builder = LineageBuilder()
    builder.add([section(LONG)])
    builder.add([])
    builder.add([section(LONG)])
    assert len(builder.lineages) == 1


def test_every_release_has_exactly_one_version_of_each_live_section(corpus: Corpus) -> None:
    for lineage in corpus.lineages:
        for release in range(len(corpus.releases)):
            assert sum(v.valid_at(release) for v in lineage.versions) <= 1


def test_corpus_survives_saving(corpus: Corpus, tmp_path: Path) -> None:
    save(corpus, tmp_path / "c.json")
    again = load(tmp_path / "c.json")
    assert again.releases == corpus.releases
    assert again.lineages == corpus.lineages


def test_repository_without_tags_uses_its_commits(tmp_path: Path) -> None:
    import subprocess

    from rag_through_time import demo

    repo = demo.create(tmp_path / "untagged")
    for name, _, _ in demo.RELEASES:
        subprocess.run(["git", "-C", str(repo), "tag", "-d", name], check=True, capture_output=True)
    found = ingest(GitRepo(repo))[0]
    assert len(found.releases) == 4
    assert found.releases[0].name.startswith("2023-02-01-")


def test_lists_of_people_are_left_out(tmp_path: Path) -> None:
    from rag_through_time.corpus import PEOPLE_FILES, _excluded

    assert _excluded("docs/Homebrew-Governance.md", PEOPLE_FILES)
    assert _excluded("docs/governance/2019-membership.md", PEOPLE_FILES)
    assert not _excluded("docs/Bottles.md", PEOPLE_FILES)
