# Independent validation and calibration · 2.6.8.6

**Decision:** Keep headline ordering. Use the [passage scorer](SCORING.md) for extra research leads only. The calibration utility works offline on private metadata. It does not change collection, ranking, storage or publication.

## Reproduce or repeat

Create separate private JSON arrays for calibration and testing. Each row needs item and event IDs, a reviewer topic, a priority label (1, 0 or null for unknown), a headline score and a body score (0–100 or null). Use the item ID and baseline score from the review report. Use significance only for successful scoring. Keep the original tracker cluster ID unless review establishes a better event grouping. Do not share an event between splits.

```json
[{"item":"example-1","event":"group-1","topic":"security","label":1,"headline":45,"body":95}]
```

Use fresh filenames outside the checkout. The following example assumes at least ten articles in each group.

```sh
python3 -B calibrate_review.py ../fit.json ../plan.json --fit-budget 10
python3 -B calibrate_review.py ../test.json ../result.json --test-plan ../plan.json
python3 -B -m unittest test_calibration_metrics
```

Keep labels blind to ranking. Reconcile duplicates before inspecting scores, freeze the split and save checksums. After choosing settings on calibration data, freeze the plan before opening test results. Treat a used test set as development data for future revisions. The offline files hold no article bodies. Keep the metadata private.

## Comparison

Each repeated report costs one reading slot. Count each known priority event once. With no headline score, the baseline uses zero. Ties favor the higher headline score then ascending item ID. Unknown judgments occupy slots but receive neither credit nor a false-positive penalty. Report unknown counts explicitly.

The combined score is the higher of the headline score and weighted article significance when significance reaches the threshold. Otherwise retain the headline score. The reference combination uses weight 1 and threshold 70. This gives the earlier advisory flag a numeric ordering for comparison. It was never the production ranking.

Search thresholds 40, 55, 70 and 90 with weights 0.8, 0.9 and 1.0. Minimize priority losses first, maximize unique hits, then minimize unknown slots and changes. Break remaining ties with a higher threshold and lower weight. The best trial can still fail. Evaluate against headlines separately.

Report paired gains, losses and displacement of unscored or unknown leads. The 95% interval uses 2,000 resamples of paired positive-event hit differences conditional on fixed rankings. Few positives, selective sampling, incomplete judgments and identical outcomes limit inference. A zero-width interval cannot establish equivalence. The expansion flag requires no known loss, no displacement of unknown or unscored leads, a positive lower bound and at least six gains. Six unanimous gains would clear a two-sided 5% exact sign test under independent symmetric changes. The flag alone never authorizes deployment. Inspect losses in both splits.

## December 18, 2026 development run

Two assistants each judged a different group of 30 articles using titles and up to four selected paragraphs without seeing ranks. The sample was deliberately enriched for priority topics and included controls. Group related coverage of one incident before testing. The 60 tracker clusters reduced to 56 conservative event groups. Each side retained 30 articles from the same 11 channels. Fifty articles were scored. Ten unavailable articles and one ambiguous report were unjudged. These are machine-assisted judgments, without human adjudication.

The selected threshold was 90 and the weight 0.9. On calibration, headline and candidate each found 8 of 12 labeled priority events. The candidate recovered agent-assisted intrusions and displaced a model launch. On 30 held-out articles, headline and candidate each found the same 6 of 9 priority events in ten slots. The reference combination found 7 with three unknown slots. Its observed advantage disappeared at five and fifteen slots. No candidate cleared the decision criteria.

The external source check is separate. Search the full index by canonical URLs and distinctive title terms, confirm dates and attribution, then check the curated archive independently. A missing historical match can reflect limited feed history. Never count it as a ranking failure. The next benchmark needs more independent agent incidents, legal orders and human review, particularly for unknown cases and security articles the current reader cannot reach.
