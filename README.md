# Submission Integrity and Plagiarism Detection

This project checks PDF, DOCX and MP4 submissions for copied content. It reads
the text from each file (for videos it transcribes the speech), compares all
files with each other, and writes a report for every file that shows exactly
which passage matches which file, with the page number or video timestamp.

## How to run

Needs Python 3.9 or newer. I developed it on Windows with CPU only. No paid
API is used.

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python run_integrity_check.py --input_dir ./sample_submissions --output_dir ./reports
```

NOTE : On Windows, if `python` is not found, use `py` instead (for example `py -m venv venv`).
The last line is the single command that runs everything. On the first run it
downloads three small models (Whisper base, all-MiniLM-L6-v2, distilgpt2).
ffmpeg comes bundled through `imageio-ffmpeg`, so nothing else needs to be
installed.

To check my results against the answer key:

```bash
python evaluate.py --input_dir ./sample_submissions
```

To test your own files, put them in the input folder and run the same command.
Every file is compared with all the other files in that folder, so adding a
file can change the results of the others. Then open
`reports/<file name>.md`.

## What the pipeline produces

For each file I get a `.json` and a `.md` report, plus `summary.md` and
`summary.csv` for the whole folder. A report has:

- a risk level (LOW, MEDIUM, HIGH or SKIPPED)
- three scores: peer similarity %, external similarity %, AI likelihood %
- every match with the matched file, score, page or timestamp, both passages,
  and the single best matching sentence pair
- a short explanation in plain words

Files that are empty, corrupt or silent are skipped with a warning and the
rest of the batch still runs.

## How it works

```
files -> extract text -> clean and chunk -> embeddings -> FAISS index
      -> peer matching -> external matching -> AI estimate -> reports
```

- `src/extractors.py`: PDF with PyMuPDF (page by page), DOCX with python-docx,
  MP4 with faster-whisper (keeps start and end time of each segment).
- `src/chunker.py`: removes extra whitespace, page numbers and repeated
  headers/footers, then splits text into sentence-based chunks.
- `src/indexer.py`: embeds chunks with all-MiniLM-L6-v2 and stores them in a
  FAISS flat index. A file is never matched with itself.
- `src/matcher.py`: compares chunks across files and filters shared templates.
- `src/external.py`: compares chunks with a small local set of Wikipedia texts
  in `reference_kb/`.
- `src/ai_detector.py`: perplexity (distilgpt2) plus sentence-length variation.
- `src/highlight.py`: finds the best matching sentence pair in two chunks.
- `src/pipeline.py`, `src/reporter.py`: puts it all together and writes reports.

**Chunking.** About 120 words per chunk with 25 words overlap for PDF and DOCX.
For video I use about 40 words with 10 overlap, so a spoken passage is closer
in size to a written one.

**Similarity.** Cosine similarity between chunk embeddings. 0.80 or more is
HIGH, 0.70 to 0.80 is MEDIUM. I fixed these numbers before looking at the
results and did not tune them on my files.

**Peer %.** Flagged chunks divided by the chunks that are not template.

**Boilerplate (Scenario 4).** If a chunk is at least 0.70 similar to chunks in
3 or more other files, I treat it as a shared template and leave it out of the
score. I used similarity instead of exact text because DOCX and PDF split the
same header at different places.

**External %.** Same idea, but against `reference_kb/`.

**AI likelihood.** 70% perplexity score and 30% burstiness score with fixed
constants. Texts under 50 words get no estimate. It is only a supporting
signal and is not part of the risk level, because it is noisy.

**Risk level.** HIGH if the larger of peer % and external % is 50 or more,
MEDIUM if 20 or more, otherwise LOW.

## Assumptions

1. Tokens are approximated by words. My chunks (about 160 tokens) are smaller
   than the suggested 200-400 because MiniLM cuts input at 256 word-pieces.
2. DOCX has no reliable page numbers, so DOCX matches are shown as `chunk N`.
3. Videos contain English speech.
4. The reference knowledge base is a few Wikipedia articles (CC BY-SA) that
   stand in for web search.
5. In an exact-copy pair both files are flagged, because the system cannot
   know which one is the original.
6. The template rule assumes a shared prompt appears in at least 3 other files.
7. All sample data is self-written, synthetic or LLM-generated. No private or
   copyrighted data.

## Sample dataset

`sample_submissions/` has 15 files (5 PDF, 8 DOCX, 2 MP4) and
`dataset_manifest.json`, which is my answer key.

| Case | Files |
|---|---|
| Exact copy | P1_supply_chain.pdf, P2_exact_copy.pdf |
| Cross-modal | M1_reads_P1.mp4 reads Section 3 of P1 (page 2) |
| Paraphrase | D1_ev_battery.docx, D2_paraphrase.docx |
| AI-generated | D3_ai_generated.docx and the boilerplate answers |
| Shared template, different answers | D4, D5, D6, p4, p5 |
| Original | D7_original.docx, M2_original_speech.mp4 |
| Copy from reference KB | X1_wiki_copy.docx |
| Empty file | P3_empty.pdf (0 bytes) |

Metrics and failure cases are in [EVALUATION.md](EVALUATION.md).

## Limitations

- AI detection is weak on short, formal text (recall 0.17).
- Whisper mishears rare names ("Veltrix" became "well-tricks"), so the
  cross-modal match is MEDIUM (0.713), not HIGH.
- Short files make percentages jump (one chunk can be 33 to 100%).
- The template filter needs enough copies of the template, and a chunk copied
  by 3 or more students would wrongly look like boilerplate.
- Typos in the text lower the similarity of paraphrases.

## Scaling to 10,000 submissions

**Pipeline.** Uploads go to object storage (S3/GCS). A message queue (Kafka,
SQS or RabbitMQ) feeds separate worker pools for extraction, speech-to-text,
embedding and scoring. Each pool scales on its own queue length, failed jobs
are retried, and corrupt files go to a dead-letter queue. It is asynchronous:
a submission gets a job id and its report appears when ready.

**CPU or GPU.** CPU workers handle PDF/DOCX parsing, chunking and reports.
GPU workers handle Whisper (faster-whisper small or medium, batched) and
embeddings (batches of 256 or more chunks). The perplexity model can run on
GPU, or only on files that already look suspicious.

**Size.** 10,000 documents with about 30 chunks each is about 300k vectors of
384 dimensions, roughly 0.5 GB. That fits in memory.

**Vector index.** Flat (exact) search is fine up to about 100k to 1M vectors
and is what I use now. Beyond that I would use HNSW (Qdrant, pgvector or FAISS)
with M of 16 to 32, efConstruction around 200, and efSearch tuned for recall
of at least 0.95. IVF-PQ is an option if memory becomes a problem. Metadata
(file, page, timestamp) is stored with each vector. I would avoid comparing
every pair: each chunk does one top-k search, and new files are added
incrementally.

**Bottlenecks and cost.**
1. Speech-to-text is the biggest cost and delay. Batching, silence filtering
   and a smaller first-pass model help.
2. Embeddings are cheap on GPU if models stay loaded in long-running workers.
3. Changing the embedding model means re-indexing everything.
4. A real web-search layer needs rate limiting and caching.
5. GPU hours for video are the main cost. Text stages are cheap.

Per-document latency is seconds for text and minutes for video. Throughput
grows almost linearly with workers because documents are independent until
the index search.

## AI tools disclosure

I used an AI assistant (Chatgpt) while building this project: for help with
debugging the code, and for writing some sample texts and
drafts of the documentation. I made the design decisions, code writing, built and labelled
the dataset, ran the pipeline . also to write the README, and wrote up the evaluation, and I can explain
the code. The files generated with an LLM on purpose are D3 and the
boilerplate answers (D4-D6, p4, p5). They are marked `ai_generated: true` in
`dataset_manifest.json`. also the Evaluation,md i write it by my own.

## Folder layout

```
run_integrity_check.py   main command
evaluate.py              metrics against the answer key
requirements.txt
src/                     pipeline code
reference_kb/            Wikipedia texts for external matching
sample_submissions/      15 test files + dataset_manifest.json
reports/                 generated reports
EVALUATION.md            metrics, failures, trade-offs
```
