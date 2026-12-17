"""Write per-document JSON / Markdown reports and a summary matrix."""
import csv
import json
from pathlib import Path
from typing import Dict, List


def _passage(m: Dict, key: str) -> str:
    return m[key].replace("\n", " ")


def _best_lines_md(m: Dict) -> List[str]:
    """Markdown block for the best matching sentence pair (if available)."""
    b = m.get("best_matching_lines")
    if not b:
        return []
    return [f"**Best matching lines (score {b['sentence_score']}):**",
            f"- This file: *{b['query_sentence']}*",
            f"- Matched: *{b['matched_sentence']}*", "",
            "Full passages:", ""]


def _explain(row: Dict) -> str:
    if row["status"] != "ok":
        return f"File skipped: {row['warning']}"
    parts = []
    peers = {m["file"] for m in row["copied_from"]}
    if peers:
        high = sum(m["level"] == "HIGH" for m in row["copied_from"])
        parts.append(
            f"{len(row['copied_from'])} passage match(es) with "
            f"{', '.join(sorted(peers))} ({high} HIGH, rest MEDIUM). "
            f"Peer similarity {row['peer_pct']}% of non-template chunks.")
    if row["external_from"]:
        kb = {m["file"] for m in row["external_from"]}
        parts.append(
            f"{len(row['external_from'])} passage(s) resemble reference "
            f"text(s): {', '.join(sorted(kb))}. External match "
            f"{row['external_pct']}%.")
    if row["template_chunks"]:
        parts.append(f"{row['template_chunks']} chunk(s) shared with "
                     f"3+ other files were treated as common template "
                     f"and excluded from scoring.")
    if row["ai_pct"] is not None:
        parts.append(f"AI-content estimate {row['ai_pct']}% (heuristic, "
                     f"noisy on short or formal text; supporting signal only).")
    return " ".join(parts) or "No significant overlap detected."


def build_json(row: Dict) -> Dict:
    peer, multi = [], []
    for m in row["copied_from"]:
        entry = {
            "matched_file": m["file"],
            "similarity_score": m["score"],
            "confidence": m["level"],
            "query_passage": _passage(m, "your_text"),
            "matched_passage": _passage(m, "their_text"),
            "location": {"query": m["your_location"],
                         "matched": m["their_location"]},
            "best_matching_lines": m.get("best_lines"),
        }
        (multi if m["cross_modal"] else peer).append(entry)
    external = [{
        "reference": m["file"], "similarity_score": m["score"],
        "confidence": m["level"],
        "query_passage": _passage(m, "your_text"),
        "reference_passage": _passage(m, "their_text"),
        "location": {"query": m["your_location"]},
        "best_matching_lines": m.get("best_lines"),
    } for m in row["external_from"]]
    return {
        "document_id": row["file"],
        "status": row["status"],
        "warning": row["warning"],
        "total_integrity_risk": row["risk"],
        "scores": {
            "peer_similarity_percentage": row["peer_pct"],
            "external_similarity_percentage": row["external_pct"],
            "ai_generated_probability": row["ai_pct"],
        },
        "peer_matches": peer,
        "multimodal_matches": multi,
        "external_matches": external,
        "explanations": _explain(row),
    }


def build_markdown(row: Dict) -> str:
    j = build_json(row)
    s = j["scores"]
    lines = [f"# Integrity report: {row['file']}", "",
             f"**Risk:** {j['total_integrity_risk']}  ",
             f"**Peer similarity:** {s['peer_similarity_percentage']}%  ",
             f"**External match:** {s['external_similarity_percentage']}%  ",
             f"**AI likelihood:** {s['ai_generated_probability']}%", "",
             "## Why", j["explanations"], ""]

    for title, items in (
            ("Peer matches (text vs text)", j["peer_matches"]),
            ("Cross-modal matches (video <-> document)",
             j["multimodal_matches"])):
        if not items:
            continue
        lines += [f"## {title}", ""]
        for n, m in enumerate(items, 1):
            lines += [
                f"### {n}. {m['matched_file']} "
                f"({m['confidence']}, score {m['similarity_score']})",
                f"- This file: **{m['location']['query']}**",
                f"- Matched file: **{m['location']['matched']}**", ""]
            lines += _best_lines_md(m)
            lines += [
                f"> **This file:** {m['query_passage']}", ">",
                f"> **Matched file:** {m['matched_passage']}", ""]

    if j["external_matches"]:
        lines += ["## External (reference KB) matches", ""]
        for n, m in enumerate(j["external_matches"], 1):
            lines += [
                f"### {n}. {m['reference']} "
                f"({m['confidence']}, score {m['similarity_score']})",
                f"- This file: **{m['location']['query']}**", ""]
            lines += _best_lines_md(m)
            lines += [
                f"> **This file:** {m['query_passage']}", ">",
                f"> **Reference:** {m['reference_passage']}", ""]
    return "\n".join(lines)


def write_reports(rows: List[Dict], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for row in rows:
        stem = Path(row["file"]).stem
        (out_dir / f"{stem}.json").write_text(
            json.dumps(build_json(row), indent=2, ensure_ascii=False),
            encoding="utf-8")
        (out_dir / f"{stem}.md").write_text(
            build_markdown(row), encoding="utf-8")

    # summary matrix (CSV)
    with open(out_dir / "summary.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["document", "status", "risk", "peer_pct",
                    "external_pct", "ai_pct", "top_match"])
        for r in rows:
            top = max(r["copied_from"], key=lambda m: m["score"],
                      default=None)
            w.writerow([r["file"], r["status"], r["risk"], r["peer_pct"],
                        r["external_pct"], r["ai_pct"],
                        top["file"] if top else ""])

    # summary matrix (Markdown)
    md = ["# Summary", "",
          "| Document | Risk | Peer % | External % | AI % | Top peer match |",
          "|---|---|---|---|---|---|"]
    for r in rows:
        top = max(r["copied_from"], key=lambda m: m["score"], default=None)
        md.append(f"| {r['file']} | {r['risk']} | {r['peer_pct']} | "
                  f"{r['external_pct']} | {r['ai_pct']} | "
                  f"{top['file'] if top else '-'} |")
    (out_dir / "summary.md").write_text("\n".join(md), encoding="utf-8")