"""Builds a small invented project with four releases, so the tool can be tried anywhere."""

import os
import subprocess
from pathlib import Path

PRODUCT = "tidepool"
_LIMITS = """# Limits

## Upload size

{size}

## Retries

A failed job is retried 3 times before it is marked as broken.
"""
_SETUP = """# {title}

## Requirements

Tidepool needs Python {python} or newer.

## {start}

Run `{command}` in an empty folder to create a project.
"""
RELEASES = (
    (
        "v1.0.0",
        "2023-02-01",
        {
            "docs/Setup.md": _SETUP.format(
                title="Setup", python="3.8", start="First project", command="tidepool init"
            ),
            "docs/Limits.md": _LIMITS.format(size="The largest upload is 50 MB per file."),
        },
    ),
    (
        "v1.1.0",
        "2023-09-12",
        {
            "docs/Limits.md": _LIMITS.format(size="The largest upload is 200 MB per file."),
        },
    ),
    (
        "v2.0.0",
        "2024-05-20",
        {
            "docs/Setup.md": None,
            "docs/Getting-Started.md": _SETUP.format(
                title="Getting started",
                python="3.10",
                start="Create a project",
                command="tidepool new",
            ),
        },
    ),
    (
        "v2.1.0",
        "2025-01-15",
        {
            "docs/Limits.md": _LIMITS.format(size="The largest upload is 2 GB per file."),
        },
    ),
)
QUESTIONS = (
    "What is the largest upload?",
    "In tidepool 1.1, what is the largest upload?",
    "In 1.0, which Python does it need?",
    "When did the largest upload change?",
    "How many times is a failed job retried?",
)


def create(folder: Path) -> Path:
    """Write the project with fixed names and dates, so its commits are always the same."""
    folder.mkdir(parents=True, exist_ok=True)

    def git(*args: str, day: str = "2023-01-01") -> None:
        stamp = f"{day}T12:00:00+00:00"
        env = {
            **os.environ,
            "GIT_AUTHOR_NAME": "Demo",
            "GIT_AUTHOR_EMAIL": "demo@example.invalid",
            "GIT_COMMITTER_NAME": "Demo",
            "GIT_COMMITTER_EMAIL": "demo@example.invalid",
            "GIT_AUTHOR_DATE": stamp,
            "GIT_COMMITTER_DATE": stamp,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
        }
        subprocess.run(["git", "-C", str(folder), *args], env=env, check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    for tag, day, files in RELEASES:
        for name, text in files.items():
            path = folder / name
            if text is None:
                path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
        git("add", "-A")
        git("commit", "-q", "-m", f"Release {tag}", day=day)
        git("tag", tag)
    return folder
