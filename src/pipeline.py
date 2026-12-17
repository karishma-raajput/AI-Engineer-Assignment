"""Run the full pipeline on a folder and return one row per document."""
from pathlib import Path
from typing import Dict, List
from src.highlight import best_sentence_pair
from src.extractors import extract_folder
from src.chunker import chunk_result
from src.indexer import ChunkIndex
from src.matcher import match_peers, find_template_chunks
from src.external import ReferenceKB, match_external
from src.ai_detector import ai_probability


def _risk(peer: float, ext: float) -> str:
    """Provisional rule (fixed now, AI score is only a supporting signal)."""
    top = max(peer, ext)
    if top >= 50:
        return "HIGH"
    if top >= 20:
        return "MEDIUM"
    return "LOW"


def analyze_folder(folder: Path, kb_dir: Path = Path("reference_kb")
                   ) -> List[Dict]:
    results = extract_folder(folder)
    chunks = []
    for r in results:
        chunks.extend(chunk_result(r))

    rows: Dict[str, Dict] = {}
    for r in results:
        rows[r.file_name] = {
            "file": r.file_name, "status": r.status, "warning": r.warning,
            "peer_pct": 0.0, "external_pct": 0.0, "ai_pct": None,
            "risk": "SKIPPED" if r.status != "ok" else "LOW",
            "copied_from": [], "external_from": [], "template_chunks": 0,
        }
        if r.status == "ok":
            text = " ".join(s.text for s in r.segments)
            rows[r.file_name]["ai_pct"] = ai_probability(text)[
                "ai_probability_pct"]

    if chunks:
        index = ChunkIndex(chunks)
        peer = match_peers(index)
        template_ids = {chunks[i].chunk_id
                        for i in find_template_chunks(index)}
        for name, p in peer.items():
            row = rows[name]
            row["peer_pct"] = p.peer_similarity_pct
            row["template_chunks"] = p.template_chunks
            for m in p.matches:
                row["copied_from"].append({
                    "file": m.matched_chunk.file_name,
                    "their_location": m.matched_chunk.location,
                    "your_location": m.query_chunk.location,
                    "score": round(m.score, 3), "level": m.level,
                    "cross_modal": m.cross_modal,
                    "your_text": m.query_chunk.text,
                    "their_text": m.matched_chunk.text,
                    "best_lines": best_sentence_pair(
                        m.query_chunk.text, m.matched_chunk.text),
                })
        try:
            kb = ReferenceKB(kb_dir)
            ext = match_external(chunks, index.vectors, kb, template_ids)
            for name, e in ext.items():
                rows[name]["external_pct"] = e.external_similarity_pct
                for m in e.matches:
                    rows[name]["external_from"].append({
                        "file": m.kb_chunk.file_name,
                        "your_location": m.query_chunk.location,
                        "score": round(m.score, 3), "level": m.level,
                        "your_text": m.query_chunk.text,
                        "their_text": m.kb_chunk.text,
                        "best_lines": best_sentence_pair(
                            m.query_chunk.text, m.kb_chunk.text),
                    })
        except ValueError:
            pass  # no reference KB found

    for row in rows.values():
        if row["status"] == "ok":
            row["risk"] = _risk(row["peer_pct"], row["external_pct"])
    return sorted(rows.values(), key=lambda r: r["file"].lower())