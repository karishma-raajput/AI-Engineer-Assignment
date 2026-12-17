"""AI-content likelihood: perplexity (distilgpt2) + burstiness heuristic.

Constants below are fixed a priori and NOT tuned on the sample dataset.
"""
import math
import re
from typing import Dict, Optional

MODEL_NAME = "distilgpt2"
MIN_WORDS = 50              # shorter text -> no reliable estimate

PPL_MIDPOINT = 40.0         # perplexity at which p_ppl = 0.5
PPL_SCALE = 0.5             # steepness in log-perplexity
CV_MIDPOINT = 0.45          # sentence-length variation at which p = 0.5
CV_SCALE = 0.10
W_PPL, W_BURST = 0.7, 0.3

_tok = None
_model = None


def _load():
    global _tok, _model
    if _model is None:
        import torch  # noqa: F401
        from transformers import AutoModelForCausalLM, AutoTokenizer
        _tok = AutoTokenizer.from_pretrained(MODEL_NAME)
        _model = AutoModelForCausalLM.from_pretrained(MODEL_NAME)
        _model.eval()
    return _tok, _model


def perplexity(text: str, window: int = 512) -> float:
    import torch
    tok, model = _load()
    ids_all = tok(text, return_tensors="pt").input_ids[0]
    nll, count = 0.0, 0
    for start in range(0, len(ids_all), window):
        ids = ids_all[start:start + window].unsqueeze(0)
        if ids.shape[1] < 2:
            continue
        with torch.no_grad():
            loss = model(ids, labels=ids).loss.item()
        k = ids.shape[1] - 1
        nll += loss * k
        count += k
    return math.exp(nll / count) if count else float("nan")


def burstiness(text: str) -> float:
    """Coefficient of variation of sentence lengths (std / mean)."""
    sents = [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    lengths = [len(s.split()) for s in sents]
    if len(lengths) < 3:
        return float("nan")
    mean = sum(lengths) / len(lengths)
    var = sum((x - mean) ** 2 for x in lengths) / len(lengths)
    return math.sqrt(var) / mean if mean else float("nan")


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def ai_probability(text: str) -> Dict[str, Optional[float]]:
    words = len(text.split())
    if words < MIN_WORDS:
        return {"ai_probability_pct": None, "perplexity": None,
                "burstiness": None, "note": f"too short ({words} words)"}

    ppl = perplexity(text)
    cv = burstiness(text)
    # low perplexity -> more AI-like ; low burstiness -> more AI-like
    p_ppl = _sigmoid((math.log(PPL_MIDPOINT) - math.log(ppl)) / PPL_SCALE)
    p_burst = _sigmoid((CV_MIDPOINT - cv) / CV_SCALE) \
        if not math.isnan(cv) else 0.5
    prob = W_PPL * p_ppl + W_BURST * p_burst
    return {"ai_probability_pct": round(100 * prob, 1),
            "perplexity": round(ppl, 1),
            "burstiness": None if math.isnan(cv) else round(cv, 3),
            "note": ""}