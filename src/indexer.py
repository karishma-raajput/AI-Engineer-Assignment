"""Embed chunks and index them with FAISS (cosine similarity)."""
from typing import List, Tuple

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from src.chunker import Chunk

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
_model = None


def get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def embed(texts: List[str]) -> np.ndarray:
    """Return L2-normalised float32 embeddings (inner product == cosine)."""
    vecs = get_model().encode(texts, normalize_embeddings=True,
                              convert_to_numpy=True, show_progress_bar=False)
    return vecs.astype("float32")


class ChunkIndex:
    def __init__(self, chunks: List[Chunk]):
        self.chunks = chunks
        self.vectors = embed([c.text for c in chunks])
        self.index = faiss.IndexFlatIP(self.vectors.shape[1])
        self.index.add(self.vectors)

    def search_other_files(self, i: int, k: int = 5
                           ) -> List[Tuple[Chunk, float]]:
        """Top-k most similar chunks to chunk i, excluding its own file."""
        query = self.chunks[i]
        # ask for all chunks, then filter (fine for a small corpus)
        n = len(self.chunks)
        scores, ids = self.index.search(self.vectors[i:i + 1], n)
        out = []
        for score, j in zip(scores[0], ids[0]):
            if self.chunks[j].file_name == query.file_name:
                continue  # self-match exclusion
            out.append((self.chunks[j], float(score)))
            if len(out) == k:
                break
        return out