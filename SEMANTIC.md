# Phase 2.5.1 · Ranked review and related reports

The frozen December 17 snapshot has 1,604 feed rows. One exact repeat stays suppressed. Of the 1,603 scored entries, 1,315 remain in the original review queue. Prior archive matches and low-signal items are still excluded. Score 75 or higher selects 100 leads (30 security, 70 models). Three pairs were folded into a 97-row shortlist. The also_review column retains secondary links. No records were removed or published.

## Method

A local [MiniLM sentence encoder](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) maps headline text into vectors. We compare each normalized vector to six topic examples and combine the strongest positive and negative similarities with explicit rules. Scores range from 0–100 and are ordering aids, not probabilities. A rule-based ceiling keeps routine coverage below 75. Legislation has a separate policy weight. The ranking does not discount older releases.

The pair search compares headline vectors within a 45-day window. It uses stricter time limits for releases, checks version differences and looks for supporting documents. Bill stages bypass semantic grouping. The original overlap flags remain visible separately. Direct pairs are suggestions to review together. The shortlist folds a lead only if directly related to a higher-ranked representative. No transitive merging. Comparing all pairs is suitable for this snapshot but uses quadratic memory.

## Evaluation

I manually labeled headlines and headline pairs for this project. These are assistant judgments about review priority and related coverage, without independent human adjudication or article-level fact checking. The sample deliberately emphasizes releases, incident signals, false friends and same-day reports. It is not random. The first 110 titles and the pairs overlap with development examples. A second 35-title challenge sample was labeled after freezing the rules.

| Test | Baseline | Enhanced |
| --- | ---: | ---: |
| Priority leads found among 69 positives in 145 titles | 35 | 62 |
| False positives among 76 negatives | 0 | 0 |
| Second sample only, positives found among 11 | 0 | 4 |
| Related pairs found among 26 positives in 57 pairs | 1 | 25 |
| Unrelated pairs flagged among 31 negatives | 1 | 1 |

The baseline high label is compared with score >=75. Pair evaluation compares original overlap links against their union with semantic suggestions. Positive means useful to review together, including documentation for a launch. The original flag for two versions of one bill counts as a false positive for grouping. Neither version is folded. The missed pair was a Sora announcement and its system card. The second sample missed seven priorities including unfamiliar model names and impersonation. The sample results cannot predict accuracy across all feeds. Review lower-ranked items before relying on the threshold.

## Reproduce locally

Use a separate Python 3.12 environment. The model files are external downloads. SHA-256 checks in semantic_review.py reject changed files. No article text is sent to an embedding service. Use the supplied SQLite snapshot for exact historical labels, since a new collection may lack the corresponding items.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-review.txt
mkdir -p minilm
base=https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main
curl -fL "$base/tokenizer.json" -o minilm/tokenizer.json
curl -fL "$base/onnx/model_quint8_avx2.onnx" -o minilm/model_quint8_avx2.onnx
python semantic_review.py ai-tracker-2.5.1.sqlite3 minilm --export reports
python evaluate_review.py ai-tracker-2.5.1.sqlite3 --report reports/evaluation.csv
python -m unittest discover
```

After new collection, rerun process_feeds.py before semantic_review.py. Exported files replace earlier reports in the selected directory. Keep editorial notes separately.
