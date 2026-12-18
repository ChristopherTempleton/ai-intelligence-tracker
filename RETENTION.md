# Article storage and retention · 2.6.8.4

The tracker continues to collect headlines and citations. Only the local [article pilot](EXTRACTION.md) offers disk caching. The six-hour workflow, coverage audit and public site do not use it. No API or paid model is involved. The cache is disposable, local and unencrypted.

## When to use it

Start with the in-memory pilot. Use a private cache only if the publisher permits storage and you expect to analyze the same article again soon. Confirm permission for every item in a batch. Use a local, unsynced directory outside Git, snapshot folders, backups and web roots. macOS and Linux users need Python 3.12 with SQLite serialization, the tracker environment and an existing parent directory. The commands below assume SNAPSHOT and ITEM identify a registered article and PRIVATE_PARENT points to that directory.

```sh
CACHE="${PRIVATE_PARENT:?choose a private parent}/article-cache"
python3 article_extract.py "$SNAPSHOT" "$ITEM" --fetch-permitted --cache-dir "$CACHE"
python3 article_cache.py sweep "$CACHE"
python3 article_cache.py sweep "$CACHE" --history "$ITEM"
```

Omit `--cache-dir` for an in-memory retrieval. Without `--fetch-permitted`, no retrieval or cache reuse occurs. The same permitted command can reuse the exact item, title, URL and extractor version. A hit avoids a second download, so it cannot detect an intervening correction. Add `--refresh` to discard the previous copy before checking the source again. A failed refresh leaves no reusable body for that item. Inactive and invalid items cannot use the cache. Warning-flagged extractions stay in memory. A hit has no new HTTP status. The pilot reports the private capture timestamp in Unix seconds and the checksum when a version was saved or reused.

## Limits and cleanup

| Resource | Policy |
| --- | --- |
| Article | Up to 1,000,000 UTF-8 bytes of cleaned text. No raw HTML, analysis or quotations in separate fields. |
| Body lifetime | One hour from cache insertion. Hits and identical writes do not renew it. Explicit refetch after removal can create a fresh version. |
| Revision history | Up to 30 days and 1,000 total versions. Each receipt includes the title, link, item, extractor, capture time, deadline, state and SHA-256 of title, URL and text. It cannot reconstruct deleted text. |
| Capacity | Up to 10 MiB of body text. Oldest bodies go first. The compacted SQLite file is capped at 16 MiB. Older receipts can be removed early to fit. |
| Working space | Allow 32 MiB for two database images during atomic replacement, plus filesystem overhead. A separate zero-length lock serializes changes. |

**Expiry is enforced on access.** Every operation runs cleanup before returning data. Idle files can contain expired bytes until the next operation. No background timer runs. The cache command `sweep` performs cleanup and reports counts. To clear all bodies immediately while keeping receipts, run the following command.

```sh
python3 article_cache.py purge "$CACHE"
```

Close any existing analysis session too. Its separate in-memory copy expires on capture, analysis or an explicit `fulltext_store.sweep(db)`. Purging the disk cache cannot revoke text already read into a process. Expired analysis, evidence offsets and entity rows are removed in memory together. Revisions use distinct IDs so offsets cannot migrate to corrected text.

## Recovery and rollback

The cache uses a dedicated owner-only directory and files (0700 and 0600). A small SQLite database is processed in memory, compacted and replaced under a lock. An interrupted write can leave a staging file until the next operation. Treat all files as private. Filesystem snapshots, device backups, synchronization or raw SQLite readers can bypass application expiry. No promise of physical erasure is possible.

Tracker backups exclude the separate cache. Backup and restore reject snapshots containing the article tables. Never archive or restore the cache alongside tracker data. On recovery use the restored tracker alone and start a new empty cache if needed. An existing cache must pass cleanup and integrity checks before the adapter returns text. If validation or persistence fails, keep the cache offline. Omit both cache flags to return to the in-memory pilot. Headline collection stays available.

## Council decision and verification

The director and analyst favored retaining source identity while minimizing copied text. The auditor required separate revision hashes and evidence tests. The architect and engineer addressed residual journal data by serializing a compact SQLite image and reserving space for atomic replacement. The main trade-off is that short-lived reuse can miss silent corrections. Refresh before relying on a current claim. No editorial weighting depends on whether a body was available.

Run the offline tests from the development checkout.

```sh
python3 -B -m unittest test_article_cache test_retention_restore test_fulltext_store test_storage
```

In a local recovery drill, 48 synthetic ASCII bodies matched the character counts of the extraction sample. The database used 528,384 bytes before expiry and 28,672 bytes afterward. All 48 immediate lookups hit. All 4,177 original IDs, titles and URLs survived backup and restore. Restoration and cache cleanup took about 0.10 seconds on the test machine. Synthetic markers were absent from the archive members, recovered files and dashboard preview. Fifteen one-million-byte inserts retained the ten newest bodies. These figures measure synthetic storage and local recovery, not future publisher sizes or production performance.
