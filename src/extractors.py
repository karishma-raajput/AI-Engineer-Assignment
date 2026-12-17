"""Extract text (with page / timestamp metadata) from PDF, DOCX and MP4."""
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional
import subprocess
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class Segment:
    """One piece of raw text plus where it came from."""
    text: str
    file_name: str
    page: Optional[int] = None        # PDF page (1-based)
    start_sec: Optional[float] = None  # video start time
    end_sec: Optional[float] = None    # video end time


@dataclass
class ExtractionResult:
    file_name: str
    status: str                        # "ok" or "skipped"
    segments: List[Segment] = field(default_factory=list)
    warning: Optional[str] = None


def _skipped(path: Path, reason: str) -> ExtractionResult:
    logger.warning("Skipping %s: %s", path.name, reason)
    return ExtractionResult(path.name, "skipped", [], reason)


# ---------------------------------------------------------------- PDF
def extract_pdf(path: Path) -> ExtractionResult:
    import pymupdf as fitz  # PyMuPDF

    if path.stat().st_size == 0:
        return _skipped(path, "zero-byte file")

    segments = []
    with fitz.open(path) as doc:
        for page_no, page in enumerate(doc, start=1):
            text = page.get_text().strip()
            if text:
                segments.append(Segment(text, path.name, page=page_no))

    if not segments:
        return _skipped(path, "no extractable text (scanned or empty PDF)")
    return ExtractionResult(path.name, "ok", segments)


# --------------------------------------------------------------- DOCX
def extract_docx(path: Path) -> ExtractionResult:
    from docx import Document

    if path.stat().st_size == 0:
        return _skipped(path, "zero-byte file")

    doc = Document(str(path))
    parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    parts.append(cell.text.strip())

    if not parts:
        return _skipped(path, "DOCX contains no text")

    # DOCX has no reliable page numbers, so page stays None.
    return ExtractionResult(path.name, "ok",
                            [Segment("\n".join(parts), path.name)])


# ---------------------------------------------------------------- MP4
_whisper_model = None


def _get_whisper(model_size: str = "base"):
    """Load the model once and reuse it for every video."""
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        logger.info("Loading Whisper model '%s' ...", model_size)
        _whisper_model = WhisperModel(model_size, device="cpu",
                                      compute_type="int8")
    return _whisper_model


def _load_audio(path: Path) -> np.ndarray:
    """Decode audio to 16 kHz mono float32 using bundled ffmpeg."""
    import imageio_ffmpeg
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-i", str(path),
           "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
    proc = subprocess.run(cmd, capture_output=True)
    return np.frombuffer(proc.stdout, dtype=np.float32)


def extract_video(path: Path, model_size: str = "base") -> ExtractionResult:
    if path.stat().st_size == 0:
        return _skipped(path, "zero-byte file")

    audio = _load_audio(path)
    if audio.size == 0:
        return _skipped(path, "video has no audio track")

    model = _get_whisper(model_size)
    raw_segments, _info = model.transcribe(audio, vad_filter=True)
    segments = [
        Segment(s.text.strip(), path.name, start_sec=s.start, end_sec=s.end)
        for s in raw_segments if s.text.strip()
    ]
    if not segments:
        return _skipped(path, "no speech detected (silent audio)")
    return ExtractionResult(path.name, "ok", segments)


EXTRACTORS = {
    ".pdf": extract_pdf,
    ".docx": extract_docx,
    ".mp4": extract_video,
}


def extract_file(path: Path) -> ExtractionResult:
    """Never raises: any failure becomes a 'skipped' result."""
    extractor = EXTRACTORS.get(path.suffix.lower())
    if extractor is None:
        return _skipped(path, f"unsupported file type '{path.suffix}'")
    try:
        return extractor(path)
    except Exception as exc:  # corrupt file, bad codec, etc.
        return _skipped(path, f"{type(exc).__name__}: {exc}")


def extract_folder(folder: Path) -> List[ExtractionResult]:
    files = sorted(p for p in folder.iterdir()
                   if p.is_file() and p.suffix.lower() in EXTRACTORS)
    return [extract_file(p) for p in files]