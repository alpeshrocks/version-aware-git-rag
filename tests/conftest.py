from pathlib import Path

import pytest

from rag_through_time import demo
from rag_through_time.corpus import Corpus, ingest
from rag_through_time.gitsource import GitRepo
from rag_through_time.search import TimeIndex


@pytest.fixture(scope="session")
def demo_repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return demo.create(tmp_path_factory.mktemp("repo") / demo.PRODUCT)


@pytest.fixture(scope="session")
def corpus(demo_repo: Path) -> Corpus:
    return ingest(GitRepo(demo_repo))[0]


@pytest.fixture(scope="session")
def index(corpus: Corpus) -> TimeIndex:
    return TimeIndex(corpus)
