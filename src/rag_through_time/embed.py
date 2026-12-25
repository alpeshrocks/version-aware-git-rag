"""Text embedders: the local ONNX model, a hashing stand-in, and an on-disk vector cache.

Copied and trimmed from the author's agentic-rag-ablation-benchmark. The model is opened offline
from a folder that already holds it, so nothing here can trigger a download.
"""

import hashlib
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt

from rag_through_time.tokenize import tokenize

Vectors = npt.NDArray[np.float32]
MODEL = "BAAI/bge-small-en-v1.5"


class Embedder(Protocol):
    name: str

    def embed_documents(self, texts: Sequence[str]) -> Vectors: ...

    def embed_query(self, text: str) -> Vectors: ...


def _unit(rows: Vectors) -> Vectors:
    norms = np.linalg.norm(rows, axis=-1, keepdims=True)
    return np.asarray(rows / np.where(norms == 0.0, 1.0, norms), dtype=np.float32)


class LocalModelEmbedder:
    """`bge-small-en-v1.5` through fastembed, on the CPU, from files already on this machine.

    The model is opened on first use, so a run whose vectors are all cached never loads it.
    """

    def __init__(self, folder: Path, threads: int = 4, batch_size: int = 16) -> None:
        self.name = MODEL
        self._folder = folder
        self._threads = threads
        self._batch = batch_size
        self._model: Any = None

    def _open(self) -> Any:
        if self._model is None:
            os.environ["HF_HUB_OFFLINE"] = "1"
            from fastembed import TextEmbedding

            self._model = TextEmbedding(
                MODEL, cache_dir=str(self._folder), threads=self._threads, local_files_only=True
            )
        return self._model

    def embed_documents(self, texts: Sequence[str]) -> Vectors:
        rows = list(self._open().embed(list(texts), batch_size=self._batch))
        return _unit(np.asarray(rows, dtype=np.float32))

    def embed_query(self, text: str) -> Vectors:
        return _unit(np.asarray(next(iter(self._open().query_embed(text))), dtype=np.float32))


class HashingEmbedder:
    """Feature hashing over word stems: no model at all, used when the real one is absent."""

    def __init__(self, dim: int = 512) -> None:
        self.name = f"hashing-{dim}"
        self.dim = dim

    def embed_query(self, text: str) -> Vectors:
        row = np.zeros(self.dim, dtype=np.float32)
        for token in tokenize(text):
            digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
            row[int.from_bytes(digest[:4], "little") % self.dim] += 1.0 if digest[4] & 1 else -1.0
        return _unit(row)

    def embed_documents(self, texts: Sequence[str]) -> Vectors:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return np.stack([self.embed_query(text) for text in texts])


def cached_documents(embedder: Embedder, texts: Sequence[str], folder: Path) -> Vectors:
    """Document vectors, reused from disk while the texts and the model stay the same."""
    digest = hashlib.sha256("\0".join([embedder.name, *texts]).encode()).hexdigest()[:20]
    path = folder / f"vectors-{digest}.npy"
    if path.exists():
        return np.asarray(np.load(path), dtype=np.float32)
    vectors = embedder.embed_documents(texts)
    folder.mkdir(parents=True, exist_ok=True)
    np.save(path, vectors)
    return vectors


def find_model(folders: Sequence[Path]) -> Path | None:
    """The first folder that already holds the embedding model."""
    for folder in folders:
        if any(folder.glob("models--*bge-small-en-v1.5*/snapshots/*/*.onnx")):
            return folder
    return None
