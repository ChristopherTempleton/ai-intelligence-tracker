# Phase 2.6.1 · Run the AI tracker

This local pipeline runs once and exits. It has no publisher, scheduler or remote storage. The public code repository excludes databases, weights and generated reports. See [storage and recovery](STORAGE.md) for the separate private backup. Use macOS or Linux with Python 3.12, SQLite 3.37 or newer and curl. Run the commands from the unpacked project folder.

## First use

The project download includes a successful snapshot in runs/ and its latest.json pointer. A source-only GitHub checkout needs the cumulative ai-tracker-2.5.6.sqlite3 file beside pipeline.py or a path to an equivalent cumulative snapshot via --seed. An empty archive lacks the 145 examples used by the ranking model.

Create the environment and obtain the two model files once. The pipeline checks both against SHA-256 hashes before use.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-review.txt
mkdir -p minilm
base=https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main
curl -fsSL "$base/tokenizer.json" -o minilm/tokenizer.json
curl -fsSL "$base/onnx/model_quint8_avx2.onnx" -o minilm/model_quint8_avx2.onnx
```

## Update everything

```sh
.venv/bin/python pipeline.py
```

The default checks all 16 feeds and eight direct pages. It refreshes the source registry from sources.csv, checks approved endpoints, validates each record, scores relevance, recovers borderline leads, ranks stories, assembles evidence groups and checks the results. On success it prints the new run directory. Open Review.html for the reading desk and Events.html for event comparisons. Keep exported human decisions separately.

## Other runs

```sh
.venv/bin/python pipeline.py --offline
.venv/bin/python pipeline.py --source deepmind --source gemini
.venv/bin/python pipeline.py --runs trial --seed ai-tracker-2.5.6.sqlite3 --model minilm --offline
.venv/bin/python -m unittest discover
```

Offline mode skips article collection. A source filter limits downloads only. The scoring stages always process the cumulative database. The archived labels are used for training and regression tests. The historical evaluation scripts are separate diagnostics because a live batch has no new manual labels.

## Output and recovery

Each run copies the current SQLite snapshot using SQLite's backup API. It builds into a temporary directory under the chosen runs folder. The lock rejects overlapping runs in that folder. After validation, a rename saves the complete directory and an atomic replacement of latest.json identifies it as current. The next run reads that marker before considering --seed. A missing file referenced by a marker causes an error. Use a different --runs folder to start a separate series.

- tracker.sqlite3 contains cumulative observations, run history and derived tables.
- changes.csv lists every new or revised report, including background material, with the previous title when available. An offline run produces a header only.
- summary.json lists per-source counts, changes, stale-source flags and output totals.
- sources-report.csv summarizes coverage for all configured sources.
- Review.html and reading-list.csv give the prioritized queue.
- Events.html, event_evidence.csv and candidate_pairs.csv contain the evidence view.
- queue.csv, ranked.csv, shortlist.csv, pairs.csv and recall exports expose intermediate results.

A nonzero exit signals failure. If any selected source fails or rejects entries, collection checks the other selected sources and then stops. No partial snapshot becomes current. Consult failed-*.json in the runs folder, then retry. Early startup or lock errors go to the terminal. A temporary network problem can delay the entire update. A targeted run can deliberately refresh just the working sources. Review the selected source list in summary.json before comparing runs.

Older runs remain on disk and consume space. Local snapshots provide rollback material on this computer only. Keep the folder named in latest.json intact. The pipeline also verifies a compressed backup under runs/backups before advancing latest.json. Off-device copies are manual. Full semantic scoring still uses a pairwise similarity matrix, so memory use grows quadratically with the number of headlines.
