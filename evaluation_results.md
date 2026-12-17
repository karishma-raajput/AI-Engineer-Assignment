# Evaluation results (auto-generated)

## Peer similarity (document-level)

| | Predicted positive | Predicted negative |
|---|---|---|
| **Actually positive** | TP = 5 | FN = 0 |
| **Actually negative** | FP = 0 | TN = 9 |

Precision = 1.00, Recall = 1.00, F1 = 1.00


## External match (document-level)

| | Predicted positive | Predicted negative |
|---|---|---|
| **Actually positive** | TP = 1 | FN = 0 |
| **Actually negative** | FP = 0 | TN = 13 |

Precision = 1.00, Recall = 1.00, F1 = 1.00


## AI-generated (cutoff 50.0%)

| | Predicted positive | Predicted negative |
|---|---|---|
| **Actually positive** | TP = 1 | FN = 5 |
| **Actually negative** | FP = 0 | TN = 8 |

Precision = 1.00, Recall = 0.17, F1 = 0.29

- False negatives (missed): p4_boilerplate.pdf, p5_boilerplate.pdf, D4_boilerplate.docx, D5_boilerplate.docx, D6_boilerplate.docx

## Degraded files

| File | Expected | Actual status |
|---|---|---|
| P3_empty.pdf | skipped | skipped |

## Template-only files (must NOT be peer-flagged)

| File | Peer % | Verdict |
|---|---|---|
| p4_boilerplate.pdf | 0.0 | OK |
| p5_boilerplate.pdf | 0.0 | OK |
| D4_boilerplate.docx | 0.0 | OK |
| D5_boilerplate.docx | 0.0 | OK |
| D6_boilerplate.docx | 0.0 | OK |

## Per-file detail

| File | Risk | Peer % | Ext % | AI % |
|---|---|---|---|---|
| D1_ev_battery.docx | HIGH | 80.0 | 0.0 | 4.7 |
| D2_paraphrase.docx | HIGH | 83.3 | 0.0 | 4.8 |
| D3_ai_generated.docx | LOW | 0.0 | 0.0 | 50.8 |
| D4_boilerplate.docx | LOW | 0.0 | 0.0 | 25.0 |
| D5_boilerplate.docx | LOW | 0.0 | 0.0 | 24.2 |
| D6_boilerplate.docx | LOW | 0.0 | 0.0 | 27.9 |
| D7_original.docx | LOW | 0.0 | 0.0 | 23.6 |
| M1_reads_P1.mp4 | MEDIUM | 33.3 | 0.0 | 31.3 |
| M2_original_speech.mp4 | LOW | 0.0 | 0.0 | None |
| P1_supply_chain.pdf | HIGH | 100.0 | 0.0 | 7.3 |
| P2_exact_copy.pdf | HIGH | 100.0 | 0.0 | 7.3 |
| P3_empty.pdf | SKIPPED | 0.0 | 0.0 | None |
| X1_wiki_copy.docx | HIGH | 0.0 | 100.0 | 42.9 |
| p4_boilerplate.pdf | LOW | 0.0 | 0.0 | 31.6 |
| p5_boilerplate.pdf | LOW | 0.0 | 0.0 | 36.7 |