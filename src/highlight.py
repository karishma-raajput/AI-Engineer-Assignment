"""Find the best matching sentence pair inside two matched chunks."""
import re
from typing import Dict, List, Optional

import numpy as np

from src.indexer import embed

_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


def _sentences(text: str, min_words: int = 4) -> List[str]:
    sents = [s.strip() for s in _SPLIT.split(text) if s.strip()]
    long_ones = [s for s in sents if len(s.split()) >= min_words]
    return long_ones or sents


def best_sentence_pair(query_text: str,
                       matched_text: str) -> Optional[Dict]:
    qs, ms = _sentences(query_text), _sentences(matched_text)
    if not qs or not ms:
        return None
    sims = embed(qs) @ embed(ms).T
    i, j = np.unravel_index(int(np.argmax(sims)), sims.shape)
    return {"query_sentence": qs[i], "matched_sentence": ms[j],
            "sentence_score": round(float(sims[i, j]), 3)}