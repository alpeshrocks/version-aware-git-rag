"""Builds, saves and loads the time-aware corpus for one repository."""

import fnmatch
import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from rag_through_time.gitsource import GitRepo, Tag, pick_releases
from rag_through_time.lineage import Lineage, LineageBuilder, MatchEvent, SectionVersion, Span
from rag_through_time.markdown import heading_key, split_sections

log = logging.getLogger(__name__)

# Lists of people are not documentation, and this repository must not carry anyone's name.
PEOPLE_FILES = (
    "*governance*",
    "*Governance*",
    "*Supporters*",
    "*Leadership*",
    "*AGM*",
    "*Membership*",
    "*Maintainer-Stipends*",
    "*Expense*",
    "*CONTRIBUTORS*",
    "*AUTHORS*",
    "*CODEOWNERS*",
)
PEOPLE_HEADINGS = frozenset({"authors", "contributors", "maintainers", "credits", "copyright"})


@dataclass(frozen=True)
class Release:
    name: str
    commit: str
    date: str
    version: tuple[int, int, int]


@dataclass
class Corpus:
    releases: list[Release]
    lineages: list[Lineage]

    @property
    def latest(self) -> int:
        return len(self.releases) - 1

    def label(self, version: SectionVersion) -> str:
        """The releases a wording was published in, written for a reader."""
        parts = []
        for span in version.spans:
            first, last = self.releases[span.first].name, self.releases[span.last].name
            if span.last == self.latest:
                parts.append(
                    f"{first} to {last} (current)" if first != last else f"{last} (current)"
                )
            else:
                parts.append(first if first == last else f"{first} to {last}")
        return ", ".join(parts)


def _excluded(path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def ingest(
    repo: GitRepo,
    prefix: str = "",
    mode: str = "minor",
    since: tuple[int, int, int] = (0, 0, 0),
    exclude: tuple[str, ...] = PEOPLE_FILES,
    fallback_commits: int = 30,
) -> tuple[Corpus, list[MatchEvent], dict[str, object]]:
    """Walk the chosen releases oldest first. Returns the corpus, fuzzy matches and a manifest."""
    tags: list[Tag] = [tag for tag in repo.tags() if tag.version >= since]
    releases = pick_releases(tags, mode)
    if len(releases) < 2:
        releases = repo.commits_touching_markdown(fallback_commits)
    builder = LineageBuilder()
    texts: dict[str, str] = {}
    kept: list[Release] = []
    rows: list[dict[str, object]] = []
    previous: Tag | None = None
    for tag in releases:
        files = [
            b for b in repo.markdown_files(tag.commit, prefix) if not _excluded(b.path, exclude)
        ]
        if not files:
            continue
        for blob in files:
            if blob.oid not in texts:
                texts[blob.oid] = repo.read_blob(blob.oid)
        sections = [
            section
            for blob in files
            for section in split_sections(blob.path, texts[blob.oid])
            if not PEOPLE_HEADINGS & {heading_key(h) for h in section.headings}
        ]
        builder.add(sections, repo.renames(previous.commit, tag.commit, prefix) if previous else {})
        listing = "\n".join(f"{b.oid} {b.path}" for b in sorted(files, key=lambda b: b.path))
        rows.append(
            {
                "release": tag.name,
                "commit": tag.commit,
                "date": tag.date,
                "files": len(files),
                "sections": len(sections),
                "listing_sha256": hashlib.sha256(listing.encode()).hexdigest(),
            }
        )
        kept.append(Release(tag.name, tag.commit, tag.date, tag.version))
        previous = tag
    if not kept:
        raise ValueError("no Markdown files were found in the chosen releases")
    log.info("%d releases, %d lineages", len(kept), len(builder.lineages))
    corpus = Corpus(kept, builder.lineages)
    manifest: dict[str, object] = {
        "docs_prefix": prefix,
        "selection": mode,
        "excluded": list(exclude),
        "distinct_blobs": len(texts),
        "releases": rows,
    }
    return corpus, builder.events, manifest


def save(corpus: Corpus, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "releases": [[r.name, r.commit, r.date, list(r.version)] for r in corpus.releases],
        "lineages": [
            {
                "id": lineage.lid,
                "versions": [
                    {
                        "uid": v.uid,
                        "path": v.path,
                        "headings": list(v.headings),
                        "text": v.text,
                        "spans": [[s.first, s.last] for s in v.spans],
                    }
                    for v in lineage.versions
                ],
            }
            for lineage in corpus.lineages
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False))


def load(path: Path) -> Corpus:
    raw = json.loads(path.read_text())
    return Corpus(
        [Release(n, c, d, (v[0], v[1], v[2])) for n, c, d, v in raw["releases"]],
        [
            Lineage(
                row["id"],
                [
                    SectionVersion(
                        v["uid"],
                        v["path"],
                        tuple(v["headings"]),
                        v["text"],
                        [Span(a, b) for a, b in v["spans"]],
                    )
                    for v in row["versions"]
                ],
            )
            for row in raw["lineages"]
        ],
    )
