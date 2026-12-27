"""Binary relevance metrics. Undefined values stay null, never a synthetic zero."""
from math import ceil, log2
from statistics import fmean


def ranked(retrieved: list[str], relevant: set[str], k: int) -> dict:
    if k < 1:
        raise ValueError("k must be positive")
    if not relevant:
        return dict(hit=None, recall=None, precision=None, rr=None, ndcg=None)
    seen = set()
    ranks = []
    for position, key in enumerate(retrieved[:k], 1):
        if key in relevant and key not in seen:
            ranks.append(position)
        seen.add(key)
    ideal = sum(1 / log2(i + 1) for i in range(1, min(k, len(relevant)) + 1))
    return dict(hit=int(bool(ranks)), recall=len(ranks) / len(relevant),
                precision=len(ranks) / k, rr=1 / ranks[0] if ranks else 0,
                ndcg=sum(1 / log2(i + 1) for i in ranks) / ideal)


def mean(values: list[float | None]) -> float | None:
    defined = [v for v in values if v is not None]
    return fmean(defined) if defined else None


def percentile(values: list[float], fraction: float) -> float | None:
    if not 0 < fraction <= 1:
        raise ValueError("Expected percentile in (0,1]")
    return sorted(values)[ceil(fraction * len(values)) - 1] if values else None

from collections import Counter
from statistics import median
import re


def latency(values: list[float]) -> dict:
    return dict(n=len(values), mean=mean(values), median=median(values) if values else None,
                p95=percentile(values, 0.95))


def word_f1(answer: str, reference: str) -> float:
    def words(value):
        return Counter(re.findall(r"\w+", value.casefold()))
    predicted, target = words(answer), words(reference)
    size = predicted.total() + target.total()
    return 2 * (predicted & target).total() / size if size else 0.0


def context_scores(found: list[str], gold: set[str], facts: list[str], passages: list[str]) -> dict:
    if not gold:
        return dict(context_precision=None, context_recall=None)
    seen, precisions = set(), []
    for i, source in enumerate(found, 1):
        if source in gold and source not in seen:
            seen.add(source)
            precisions.append(len(seen) / i)
    covered = [any(re.search(r"(?<!\w)" + re.escape(f) + r"(?!\w)", p, re.I)
                   for p in passages) for f in facts]
    return dict(context_precision=mean(precisions) or 0.0, context_recall=mean(covered))


def supported_fraction(quotes: list[str], passages: list[str]) -> float | None:
    return mean([any(bool(q.strip()) and q in p for p in passages) for q in quotes])
