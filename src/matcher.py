"""Peer-to-peer matching with a similarity-based boilerplate filter."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Set

from src.chunker import Chunk
from src.indexer import ChunkIndex

HIGH_THRESHOLD = 0.80
MEDIUM_THRESHOLD = 0.70
TEMPLATE_MIN_FILES = 3   # chunk similar to >=3 other files => template


@dataclass
class Match:
    query_chunk: Chunk
    matched_chunk: Chunk
    score: float
    level: str            # "HIGH" or "MEDIUM"
    cross_modal: bool


@dataclass
class DocPeerResult:
    file_name: str
    total_chunks: int
    template_chunks: int
    flagged_chunks: int
    high_chunks: int
    peer_similarity_pct: float
    matches: List[Match] = field(default_factory=list)


def _modality(file_name: str) -> str:
    return "video" if Path(file_name).suffix.lower() == ".mp4" else "text"


def _level(score: float) -> str:
    return "HIGH" if score >= HIGH_THRESHOLD else "MEDIUM"


def find_template_chunks(index: ChunkIndex) -> Set[int]:
    """Indices of chunks that are near-identical across many other files."""
    templates: Set[int] = set()
    n = len(index.chunks)
    for i in range(n):
        files = {c.file_name for c, s in index.search_other_files(i, k=n)
                 if s >= MEDIUM_THRESHOLD}
        if len(files) >= TEMPLATE_MIN_FILES:
            templates.add(i)
    return templates


def match_peers(index: ChunkIndex) -> Dict[str, DocPeerResult]:
    """Compute peer matches and doc-level peer % for every file."""
    chunks = index.chunks
    n = len(chunks)
    templates = find_template_chunks(index)
    template_ids = {chunks[i].chunk_id for i in templates}

    per_file_total: Dict[str, int] = {}
    per_file_template: Dict[str, int] = {}
    per_file_matches: Dict[str, List[Match]] = {}
    flagged: Dict[str, Set[str]] = {}
    high: Dict[str, Set[str]] = {}

    for i, q in enumerate(chunks):
        name = q.file_name
        per_file_total[name] = per_file_total.get(name, 0) + 1
        per_file_matches.setdefault(name, [])
        flagged.setdefault(name, set())
        high.setdefault(name, set())

        if i in templates:
            per_file_template[name] = per_file_template.get(name, 0) + 1
            continue

        best_per_file: Dict[str, Match] = {}
        for m, score in index.search_other_files(i, k=n):
            if score < MEDIUM_THRESHOLD:
                break  # results are sorted, nothing better follows
            if m.chunk_id in template_ids:
                continue
            if m.file_name not in best_per_file:  # first = best score
                best_per_file[m.file_name] = Match(
                    q, m, score, _level(score),
                    _modality(q.file_name) != _modality(m.file_name))

        for match in best_per_file.values():
            per_file_matches[name].append(match)
            flagged[name].add(q.chunk_id)
            if match.level == "HIGH":
                high[name].add(q.chunk_id)

    results: Dict[str, DocPeerResult] = {}
    for name, total in per_file_total.items():
        tmpl = per_file_template.get(name, 0)
        scorable = total - tmpl
        pct = 100.0 * len(flagged[name]) / scorable if scorable else 0.0
        matches = sorted(per_file_matches[name], key=lambda m: -m.score)
        results[name] = DocPeerResult(
            name, total, tmpl, len(flagged[name]), len(high[name]),
            round(pct, 1), matches)
    return results