"""Read-only access to a git repository's history.

Only four git subcommands can be reached from here, all of them readers, and optional locks are
switched off, so pointing this tool at a repository in daily use never changes it.
"""

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

ALLOWED = frozenset({"show", "log", "ls-tree", "diff"})
_TAG = re.compile(r"^(?:[A-Za-z][\w]*[-_/])?[vV]?(\d+)\.(\d+)(?:\.(\d+))?$")


class GitError(RuntimeError):
    """A git command failed, or was not one of the permitted readers."""


@dataclass(frozen=True)
class Tag:
    """A release tag, or a plain commit when a repository has no release tags."""

    name: str
    commit: str
    date: str
    version: tuple[int, int, int]


@dataclass(frozen=True)
class Blob:
    path: str
    oid: str


class GitRepo:
    def __init__(self, root: Path) -> None:
        self.root = root

    def run(self, command: str, *args: str) -> str:
        if command not in ALLOWED:
            raise GitError(f"git {command} is not a permitted read-only command")
        env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1", "LC_ALL": "C"}
        done = subprocess.run(
            ["git", "-C", str(self.root), "--no-pager", command, *args],
            capture_output=True,
            env=env,
            check=False,
        )
        if done.returncode != 0:
            raise GitError(
                done.stderr.decode("utf-8", "replace").strip() or f"git {command} failed"
            )
        return done.stdout.decode("utf-8", "replace")

    def head(self) -> str:
        return self.run("log", "-1", "--format=%H").strip()

    def tags(self) -> list[Tag]:
        """Release-like tags, oldest version first. `1.2` is read as `1.2.0`."""
        out: dict[tuple[int, int, int], Tag] = {}
        listing = self.run(
            "log", "--no-walk", "--tags", "--decorate=full", "--format=%H%x09%cs%x09%D"
        )
        for line in listing.splitlines():
            commit, date, names = line.split("\t", 2)
            for ref in names.split(", "):
                if not ref.startswith("tag: refs/tags/"):
                    continue
                name = ref.removeprefix("tag: refs/tags/")
                match = _TAG.match(name)
                if match:
                    major, minor, patch = match.groups()
                    version = (int(major), int(minor), int(patch or 0))
                    out.setdefault(version, Tag(name, commit, date, version))
        return [out[version] for version in sorted(out)]

    def commits_touching_markdown(self, limit: int) -> list[Tag]:
        """Evenly spaced commits that changed Markdown, for repositories without release tags."""
        listing = self.run("log", "--first-parent", "--format=%H%x09%cs", "--", "*.md")
        rows = [line.split("\t") for line in listing.splitlines()][::-1]
        if len(rows) > limit:
            step = (len(rows) - 1) / (limit - 1)
            rows = [rows[round(i * step)] for i in range(limit)]
        return [
            Tag(f"{date}-{commit[:7]}", commit, date, (0, 0, i))
            for i, (commit, date) in enumerate(rows)
        ]

    def markdown_files(self, commit: str, prefix: str = "") -> list[Blob]:
        args = ["-r", "-z", commit]
        if prefix:
            args += ["--", prefix]
        blobs = []
        for entry in self.run("ls-tree", *args).split("\0"):
            if not entry:
                continue
            meta, path = entry.split("\t", 1)
            _mode, kind, oid = meta.split()
            if kind == "blob" and path.lower().endswith((".md", ".markdown")):
                blobs.append(Blob(path, oid))
        return blobs

    def read_blob(self, oid: str) -> str:
        return self.run("show", oid)

    def renames(self, old: str, new: str, prefix: str = "") -> dict[str, str]:
        """Files git itself regards as renamed between two commits, as old path to new path."""
        args = ["-M50%", "--diff-filter=R", "--name-status", "-z", old, new]
        if prefix:
            args += ["--", prefix]
        parts = self.run("diff", *args).split("\0")
        found = {}
        for i in range(0, len(parts) - 2, 3):
            if parts[i].startswith("R"):
                found[parts[i + 1]] = parts[i + 2]
        return found


def pick_releases(tags: list[Tag], mode: str = "minor") -> list[Tag]:
    """Choose the releases to index.

    `minor` keeps the first release of every major.minor line plus the newest release, `major`
    keeps the first of every major line plus the newest, and `all` keeps everything.
    """
    if mode == "all" or len(tags) <= 2:
        return list(tags)
    if mode not in {"minor", "major"}:
        raise ValueError(f"unknown release selection: {mode}")
    width = 2 if mode == "minor" else 1
    chosen: dict[tuple[int, ...], Tag] = {}
    for tag in tags:
        chosen.setdefault(tag.version[:width], tag)
    picked = list(chosen.values())
    if picked[-1] != tags[-1]:
        picked.append(tags[-1])
    return picked
