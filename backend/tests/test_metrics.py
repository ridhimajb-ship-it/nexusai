from math import log2
import pytest
from app.services.evaluation.metrics import ranked, mean, percentile


def test_binary_relevance():
    scores = ranked(["x","a","a","b"], {"a","b"}, 3)
    assert scores["precision"] == pytest.approx(1/3)
    assert scores["rr"] == scores["recall"] == 0.5
    assert scores["ndcg"] == pytest.approx((1/log2(3))/(1+1/log2(3)))
    assert scores["hit"] == 1
    assert ranked(["a","b"], {"a","b"}, 2)["ndcg"] == 1
    assert ranked([], {"a"}, 2)["rr"] == 0
    assert all(v is None for v in ranked(["b"], set(), 1).values())
    assert mean([1,0,None]) == 0.5
    assert mean([]) is None
    assert percentile(list(range(1,21)), .95) == 19
    assert percentile([], .95) is None

def test_generation_proxies_and_latency():
    from app.services.evaluation.metrics import context_scores, supported_fraction, word_f1, latency
    scores = context_scores(["z","x","y"], {"x","y"}, ["15 days","30 days"], ["15 days only"])
    assert scores["context_precision"] == pytest.approx((.5+2/3)/2)
    assert scores["context_recall"] == .5
    assert supported_fraction(["a","b"],["a"]) == .5
    assert supported_fraction([],[]) is None
    assert word_f1("one one two","one four") == .4
    assert latency([1,2,3,10]) == {"n":4,"mean":4,"median":2.5,"p95":10}
    assert latency([])["median"] is None
