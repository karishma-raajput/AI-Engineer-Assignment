"""External similarity against a local reference knowledge base."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Set

import numpy as np

from src.chunker import Chunk, chunk_result
from src.extractors import ExtractionResult, Segment
from src.indexer import embed

HIGH_THRESHOLD = 0.80
MEDIUM_THRESHOLD = 0.70


@dataclass
class ExternalMatch:
    query_chunk: Chunk
    kb_chunk: Chunk
    score: float
    level: str


@dataclass
class ExternalResult:
    file_name: str
    total_chunks: int
    flagged_chunks: int
    external_similarity_pct: float
    matches: List[ExternalMatch] = field(default_factory=list)


class ReferenceKB:
    def __init__(self, kb_dir: Path):
        self.chunks: List[Chunk] = []
        for path in sorted(Path(kb_dir).glob("*.txt")):
            text = path.read_text(encoding="utf-8", errors="ignore")
            res = ExtractionResult(path.name, "ok",
                                   [Segment(text, path.name)])
            self.chunks.extend(chunk_result(res))
        if not self.chunks:
            raise ValueError(f"No reference texts found in {kb_dir}")
        self.vectors = embed([c.text for c in self.chunks])


def match_external(chunks: List[Chunk], vectors: np.ndarray,
                   kb: ReferenceKB,
                   exclude_chunk_ids: Set[str] = frozenset()
                   ) -> Dict[str, ExternalResult]:
    """Compare every submission chunk with the KB (cosine = dot product)."""
    sims = vectors @ kb.vectors.T          # (n_chunks, n_kb_chunks)
    stats: Dict[str, dict] = {}

    for i, q in enumerate(chunks):
        s = stats.setdefault(q.file_name,
                             {"total": 0, "flagged": 0, "matches": []})
        if q.chunk_id in exclude_chunk_ids:
            continue
        s["total"] += 1
        j = int(np.argmax(sims[i]))
        score = float(sims[i, j])
        if score >= MEDIUM_THRESHOLD:
            level = "HIGH" if score >= HIGH_THRESHOLD else "MEDIUM"
            s["flagged"] += 1
            s["matches"].append(ExternalMatch(q, kb.chunks[j], score, level))

    results = {}
    for name, s in stats.items():
        pct = 100.0 * s["flagged"] / s["total"] if s["total"] else 0.0
        matches = sorted(s["matches"], key=lambda m: -m.score)
        results[name] = ExternalResult(name, s["total"], s["flagged"],
                                       round(pct, 1), matches)
    return results