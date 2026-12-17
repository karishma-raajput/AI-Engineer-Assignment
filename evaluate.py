"""Compare pipeline output with dataset_manifest.json (ground truth)."""
import argparse
import json
import logging
from pathlib import Path

from src.pipeline import analyze_folder

AI_CUTOFF = 50.0   # fixed a priori


def _metrics(tp, fp, fn, tn):
    p = tp / (tp + fp) if tp + fp else float("nan")
    r = tp / (tp + fn) if tp + fn else float("nan")
    f1 = 2 * p * r / (p + r) if p == p and r == r and (p + r) else float("nan")
    return p, r, f1


def _report(title, truth, pred, files, out):
    tp = [f for f in files if truth[f] and pred[f]]
    fp = [f for f in files if not truth[f] and pred[f]]
    fn = [f for f in files if truth[f] and not pred[f]]
    tn = [f for f in files if not truth[f] and not pred[f]]
    p, r, f1 = _metrics(len(tp), len(fp), len(fn), len(tn))
    out += [f"## {title}", "",
            "| | Predicted positive | Predicted negative |",
            "|---|---|---|",
            f"| **Actually positive** | TP = {len(tp)} | FN = {len(fn)} |",
            f"| **Actually negative** | FP = {len(fp)} | TN = {len(tn)} |", "",
            f"Precision = {p:.2f}, Recall = {r:.2f}, F1 = {f1:.2f}", ""]
    if fp:
        out.append(f"- False positives: {', '.join(fp)}")
    if fn:
        out.append(f"- False negatives (missed): {', '.join(fn)}")
    out.append("")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input_dir", type=Path, default=Path("dataset"))
    ap.add_argument("--manifest", type=Path, default=None)
    ap.add_argument("--output", type=Path, default=Path("evaluation_results.md"))
    args = ap.parse_args()
    logging.basicConfig(level=logging.ERROR)

    manifest_path = args.manifest or args.input_dir / "dataset_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files_meta = manifest["files"]

    rows = {r["file"]: r for r in analyze_folder(args.input_dir)}
    missing = [f for f in files_meta if f not in rows]
    extra = [f for f in rows if f not in files_meta]
    out = ["# Evaluation results (auto-generated)", ""]
    if missing:
        out += [f"**Manifest files not found in folder:** {missing}", ""]
    if extra:
        out += [f"**Folder files not in manifest (ignored):** {extra}", ""]

    pair_members = {f for pair in manifest.get("expected_plagiarism_pairs", [])
                    for f in pair}
    skipped_expected = set(manifest.get("expected_skipped_files", []))
    ext_expected = set(manifest.get("expected_external_copies", []))

    scored = [f for f in files_meta
              if f in rows and f not in skipped_expected]

    peer_truth = {f: (files_meta[f].get("peer_copy_of") is not None
                      or f in pair_members) for f in scored}
    peer_pred = {f: rows[f]["peer_pct"] > 0 for f in scored}
    _report("Peer similarity (document-level)", peer_truth, peer_pred,
            scored, out)

    ext_truth = {f: f in ext_expected for f in scored}
    ext_pred = {f: rows[f]["external_pct"] > 0 for f in scored}
    _report("External match (document-level)", ext_truth, ext_pred,
            scored, out)

    ai_truth = {f: bool(files_meta[f].get("ai_generated")) for f in scored}
    ai_pred = {f: (rows[f]["ai_pct"] or 0) >= AI_CUTOFF for f in scored}
    _report(f"AI-generated (cutoff {AI_CUTOFF}%)", ai_truth, ai_pred,
            scored, out)

    out += ["## Degraded files", "",
            "| File | Expected | Actual status |", "|---|---|---|"]
    for f in sorted(skipped_expected):
        st = rows[f]["status"] if f in rows else "missing"
        out.append(f"| {f} | skipped | {st} |")
    out.append("")

    out += ["## Template-only files (must NOT be peer-flagged)", "",
            "| File | Peer % | Verdict |", "|---|---|---|"]
    for f, m in files_meta.items():
        if m.get("shared_template_only") and f in rows:
            ok = "OK" if rows[f]["peer_pct"] == 0 else "FALSE POSITIVE"
            out.append(f"| {f} | {rows[f]['peer_pct']} | {ok} |")
    out.append("")

    out += ["## Per-file detail", "",
            "| File | Risk | Peer % | Ext % | AI % |", "|---|---|---|---|---|"]
    for f in sorted(rows):
        r = rows[f]
        out.append(f"| {f} | {r['risk']} | {r['peer_pct']} | "
                   f"{r['external_pct']} | {r['ai_pct']} |")

    text = "\n".join(out)
    args.output.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nSaved to {args.output.resolve()}")


if __name__ == "__main__":
    main()