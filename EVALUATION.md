----Evaluation---
All numbers come from "python evaluation.py --input_dir ./sample_submission" (raw ouput : `evaluation_results.md`), measured against
`dataset_manifest.json`. Thresholds (0.80 HIGH, 0.70 MEDIUM), Chunks size, the risk rule and the AI detector constants were fixed before evaluation and were never tuned on these files.

---Dataset (15 submission files + manifest)
5 Pdfs, 7 Doc, 2 MP4. self -written , LLM-generated or synthetic; no copyrighted data.


Exact copy | p1 / P2 |
Cross-model | M1 reads section 3 of P1 aloud (page 2) |
Paraphrase | D1 / D2 |


AI-generated |  D3 and the 5 boilerplate answer (D4, D5, D6, p4, p5) |
shared  template, no peer copy |D4, D5, D6, p4, p5 (same case prompt header) |
External copy | X1 (paragraph copied from the reference KB) |
Degraded | P3_empty.pdf (0 bytes) |

-----Ground - Truth corrections made for factual reasons, not to improve scrores )---------

M2_original_speech,mp4 is an original speech in which I explain one of my own projects in my words.

The boilerplates answers (D4, D5, D6, p4, p5) were written with an LLm , si they are labellled 'ai_generated - true' in the manifest.
A silient MP4 was tested in an earlier run (correctly skipped , 'no speech detected') ans removed from the final dataset to stay within the 10-15 files limit.

Limitation : the dataset is smalll and syntheticm so metrics are indicative only.

---------2 Metrics (Document level)---------

** peer similarity ** (positive = number of a copy pair)

| | Pred. positive | Pred. negative |
| |                |---  |
| Actually positive | 5 | 0 |
| Actually negative | 0 | 9 |

Precision 1.00, Recall 1.00.

** External Maatch ** (Positive = X1)

| | Pred. positive | Pred. negative |
|---|---|---|
| Actually positive | 1 | 0 |
| Actually negative | 0 | 13 |

Precision 1.00, Recall 1.00.
**AI -Generated ** (Cutoff 50%)

| | Pred. positive | Pred. negative |
|---|---|---|
| Actually positive | 1 | 5 |
| Actually negative | 0 | 8 |

Precision 1.00, **Recall 0.17** F1 0.29.

Degraded files: P3 (0 bytes) skipped with a warning, no crash. 
Scenario 4 : all 5 template-sharing files have peer % = 0.0.
false alarms on originals : D7 and M3 are low (peer 0 , external 0).
 

perfect peer/externa; scores reflect a tiny, easy dataset, not production accuracy. DOcument level also hides the chunks-level weakness.

----failure analysis
##### 3.1 AI detecter misses most AI text (recall 0.17)
Only D3 (50.8%) crosses the 50% cutoff. The five AI-written boilerplates answers scored 24-37%, and D7 (human ) scored 23.6%, so the score ranges overlap. 
Cause : perplexity and burstiness are  noisy on 100-130 words texts; distilgpt2is an old, so modern LLM  test looks ""human" ti it;formal text (X1, wikipedia) scored 42.9% consequences: D3 has risk Low because AI% is excluded from the risk rule. fix a trained classifier (eg RoBERTa), longer scoring windows, calibration on a larger labelled set, and a seperate AI-suspected" flag.

### 3.2 Cross-model match is only MEDIUM and 1 of 3 chunks
M1 matched the right page (page 2) at 0.713, not HIGH; one of three chunks passed 0.70 (peer % 33.3). Cause : Whisper errors ('Veltrix' heard as 'well tricks', 'dispatch' as 'dispassion', 'reroute' as re-roads) and the PDF chunks (~120 words, several paragraphs) is larger than spoken passeage, which dilutes similarity. smaller video chunks moved the  score only 0.702 to 0.713 fix: sentence-window matching, ASR post correction with a domain vacubulary, a larger Whisper model.


3.3 Typos-heavy paraphrases lowers similarity
D1 vs D2 : best chunks 0.873, others 0.52-0.73 (one HIGH, rest MEDIUM). Typos, reordered clauses and shifted chunk boundaries misalign chunks. DOcument level still flags both. fix: sentence level alignment , spell normalization.

###3.4 Template filter is fragile (observed false positives)
The rule "a chunks similar (>= 0.70) to chunks in 3+ other files is a template" depends on how many template files exist and on chunks boundaries. DOCX and PDF split the same header at different points, so the filter works only when enough template copies exist (5 here, 0 false positives). with fewer copies it can miss the template nd flage original answers. ALso , achunks genuinly copies by 3+ students would be treated as boilerplate (false negatuve).
Fix: Strip known  prompt text before chunking. or require that a template chunk has no single source.

### 3.5 Other Limitations
P1 and P2 are bothe flagged  the system cannot tell which is the original  without submission timesapmts.
-short files make percentage jumpy (1 chunk = 33-100%). M3 was too short (<50 words fpr an AI estimate.
- A generic-definition text can  resemble  a Wikipedia KB by topic alone (seen with the removed M2) ; a true copy and a generic definition are hard to seperate by embeddings.
-Besr matching sentence on PDFs can be long because PDF text has feq full stops.


*## Trade -off analysis 
** Embedding model- all-MiniLM-L6-v2.** 384 dims, -90MB, Fast on CPU, good sementic quality . limit: 256 word-pieces, so chunks are ~120 words. larger model(all-mpnet-base-v2, bge) gives better paraphrases/cross modes scores but are several times slower and heavier; not justified for CPU -pnly prototype.

- Index : FAISS IndexFlatIP on normalised vecotrs.** EXact search , no tuning, ideal at ~50 chunks. HSW pays off beyound ~100-1M vecotrs by trading  little recall for speed (see Readme scaling section).

- ASR: faster-Whisper base(ins8, CPU) . ** Fast on short clipes; weaker on reare name ans accentss.

** AI detector : perplecxity + burstiness. Reproducible and explainable , but low recall()3.1