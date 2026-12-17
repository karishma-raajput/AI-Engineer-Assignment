"""Clean extracted text and split it into overlapping, sentence-aware chunks."""
import re
from collections import Counter
from dataclasses import dataclass
from typing import List, Optional

from src.extractors import ExtractionResult, Segment

# PDF / DOCX chunking
TARGET_WORDS = 120
OVERLAP_WORDS = 25

# Video transcripts: smaller chunks so one spoken passage can line up
# with one written passage (see EVALUATION.md, cross-modal section).
VIDEO_TARGET_WORDS = 40
VIDEO_OVERLAP_WORDS = 10

MIN_CHUNK_WORDS = 15   # tiny leftovers get merged / dropped


@dataclass
class Chunk:
    chunk_id: str
    file_name: str
    text: str
    chunk_index: int
    page_start: Optional[int] = None
    page_end: Optional[int] = None
    start_sec: Optional[float] = None
    end_sec: Optional[float] = None

    @property
    def location(self) -> str:
        if self.page_start is not None:
            if self.page_start == self.page_end:
                return f"page {self.page_start}"
            return f"pages {self.page_start}-{self.page_end}"
        if self.start_sec is not None:
            return f"{_fmt(self.start_sec)} - {_fmt(self.end_sec)}"
        return f"chunk {self.chunk_index}"


def _fmt(sec: float) -> str:
    sec = int(round(sec))
    return f"{sec // 3600:02d}:{(sec % 3600) // 60:02d}:{sec % 60:02d}"


# ---------------------------------------------------------------- clean
def _normalize(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def _strip_headers_footers(segments: List[Segment]) -> List[Segment]:
    """Remove page-number-only lines and lines repeated on >=50% of pages."""
    pdf_segs = [s for s in segments if s.page is not None]
    if len(pdf_segs) < 2:
        # single page: only drop lines that are just a page number
        for s in segments:
            s.text = "\n".join(
                ln for ln in s.text.split("\n")
                if not re.fullmatch(r"\s*(page\s*)?\d+(\s*of\s*\d+)?\s*", ln, re.I))
        return segments

    counts = Counter()
    for s in pdf_segs:
        for ln in {l.strip() for l in s.text.split("\n") if l.strip()}:
            counts[ln] += 1
    threshold = max(2, int(0.5 * len(pdf_segs)))
    repeated = {ln for ln, c in counts.items() if c >= threshold}

    for s in pdf_segs:
        kept = []
        for ln in s.text.split("\n"):
            stripped = ln.strip()
            if stripped in repeated:
                continue
            if re.fullmatch(r"(page\s*)?\d+(\s*of\s*\d+)?", stripped, re.I):
                continue
            kept.append(ln)
        s.text = "\n".join(kept)
    return segments


# ------------------------------------------------------------ sentences
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


def _sentences(seg: Segment):
    """Yield (sentence, segment) pairs so each sentence keeps its origin."""
    for sent in _SENT_SPLIT.split(_normalize(seg.text)):
        sent = sent.strip()
        if sent:
            yield sent, seg


# ---------------------------------------------------------------- chunk
def chunk_result(result: ExtractionResult) -> List[Chunk]:
    if result.status != "ok":
        return []

    segments = _strip_headers_footers(result.segments)
    items = [pair for seg in segments for pair in _sentences(seg)]
    if not items:
        return []

    # Video transcripts (segments carry timestamps) use smaller chunks.
    is_video = any(s.start_sec is not None for s in segments)
    target = VIDEO_TARGET_WORDS if is_video else TARGET_WORDS
    overlap = VIDEO_OVERLAP_WORDS if is_video else OVERLAP_WORDS

    chunks: List[Chunk] = []
    current: list = []   # list of (sentence, segment)
    words = 0

    def flush():
        nonlocal current, words
        if not current:
            return
        segs = [s for _, s in current]
        pages = [s.page for s in segs if s.page is not None]
        starts = [s.start_sec for s in segs if s.start_sec is not None]
        ends = [s.end_sec for s in segs if s.end_sec is not None]
        chunks.append(Chunk(
            chunk_id=f"{result.file_name}::{len(chunks)}",
            file_name=result.file_name,
            text=" ".join(t for t, _ in current),
            chunk_index=len(chunks),
            page_start=min(pages) if pages else None,
            page_end=max(pages) if pages else None,
            start_sec=min(starts) if starts else None,
            end_sec=max(ends) if ends else None,
        ))
        # keep the last ~overlap words as the start of the next chunk
        tail, w = [], 0
        for item in reversed(current):
            n = len(item[0].split())
            if w + n > overlap:
                break
            tail.insert(0, item)
            w += n
        current, words = tail, w

    for sent, seg in items:
        n = len(sent.split())
        if words + n > target and words > overlap:
            flush()
        current.append((sent, seg))
        words += n
    # final leftover: only emit if it has new content beyond the overlap
    if current and (not chunks or words > overlap or len(chunks) == 0):
        flush()

    # drop tiny chunks (unless it is the only one)
    if len(chunks) > 1:
        chunks = [c for c in chunks if len(c.text.split()) >= MIN_CHUNK_WORDS]
        for i, c in enumerate(chunks):
            c.chunk_index = i
            c.chunk_id = f"{c.file_name}::{i}"
    return chunks