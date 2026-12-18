"""Offline top-k review metrics with event-level paired resampling."""
from math import isfinite
from random import Random

BOOTSTRAP_SEED = 2686
BOOTSTRAP_DRAWS = 2000


def _slots(selected):
    events = {row['event'] for row in selected}
    return dict(
        ids=[row['item'] for row in selected],
        hits=sorted({row['event'] for row in selected if row['label'] == 1}),
        false=sum(row['label'] == 0 for row in selected),
        unknown=sum(row['label'] is None for row in selected),
        duplicate=len(selected) - len(events),
    )


def _interval(changes):
    """Resample paired hit differences, including events that both systems missed."""
    if len(set(changes)) == 1:
        return [changes[0] * 1.0] * 2
    rng = Random(BOOTSTRAP_SEED)
    n = len(changes)
    draws = sorted(sum(rng.choices(changes, k=n)) / n for _ in range(BOOTSTRAP_DRAWS))
    tail = BOOTSTRAP_DRAWS // 40
    return [draws[tail], draws[-tail - 1]]


def _numeric(value):
    return type(value) in (int, float) and isfinite(value)


def evaluate(rows, k, weight, threshold):
    """Compare two fixed review queues at the same slot budget.

    Each repeated event consumes another slot and can also be false or unknown.
    Only explicitly positive slots credit a hit. Delta is a fraction of unique
    positive events. With no positives, delta and ci95 are both None.

    The percentile interval conditions on the labels, sample, settings and fixed
    rankings. It excludes selection and tuning uncertainty. A small sample or
    identical paired differences can give misleadingly narrow intervals.
    """
    if type(k) is not int or k < 0:
        raise ValueError('Expected a nonnegative slot budget')
    if not _numeric(weight) or weight < 0 or not _numeric(threshold) or not 0 <= threshold <= 100:
        raise ValueError('Invalid calibration settings')

    rows = list(rows)
    items = set()
    for row in rows:
        if any(not isinstance(row[field], str) or not row[field].strip() for field in ('item', 'event')):
            raise ValueError('Expected nonempty item and event IDs')
        if row['item'] in items:
            raise ValueError('Duplicate item ID')
        items.add(row['item'])
        if row['label'] not in (0, 1, None):
            raise ValueError('Unknown relevance label')
        for field in ('headline', 'body'):
            value = row[field]
            if value is not None and (not _numeric(value) or not 0 <= value <= 100):
                raise ValueError('Expected a score between 0 and 100 or None')

    def rank(row, use_body):
        headline = row['headline'] or 0
        body = row['body']
        score = headline
        if use_body and body is not None and body >= threshold:
            score = max(headline, body * weight)
        return -score, -headline, row['item']

    baseline = _slots(sorted(rows, key=lambda row: rank(row, False))[:k])
    hybrid = _slots(sorted(rows, key=lambda row: rank(row, True))[:k])
    positives = sorted({row['event'] for row in rows if row['label'] == 1})
    before, after = set(baseline['hits']), set(hybrid['hits'])
    changes = [(event in after) - (event in before) for event in positives]
    return dict(baseline=baseline, hybrid=hybrid, gained=sorted(after - before),
                lost=sorted(before - after), positive_events=len(positives),
                delta=sum(changes) / len(changes) if changes else None,
                ci95=_interval(changes) if changes else None)
