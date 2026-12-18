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

The default checks all 20 feeds and eight direct pages. It refreshes the source registry from sources.csv, checks approved endpoints, validates each record, scores relevance, recovers borderline leads, ranks stories, assembles evidence groups and checks the results. On success it prints the new run directory. Open Review.html for the reading desk and Events.html for event comparisons. Keep exported human decisions separately.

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

The pipeline retries failed channels once after trying every other channel. A malformed response rejects the entire source batch before writing. Successful sources can advance independently. The database retains earlier reports from failed channels. See failed_sources, attempts and sources in summary.json. All sources failing, invalid totals or an integrity failure still stop promotion.

## Morning Edition

The morning_edition table and morning-edition.json hold proposed stories from the most recent 14 days. The selector uses the entire validated event index independently of the high-recall reading list. It allows at most three AI security or misuse stories and one each for major eDiscovery, model, legislative and CEO developments. Slots may stay empty. Independent newsroom coverage of attributed remarks is a proxy for discussion. Verify the original statements, significance and any incident allegations before publication.

Generate an offline review copy with `python3 edition_preview.py path/to/tracker.sqlite3 /path/outside/repo/review.html`. It includes private headlines. Never upload the output to Pages.

## Full-text experiments

See [full-text architecture](FULLTEXT.md) for the isolated analysis interface. Scheduled runs continue to use headlines and metadata.
