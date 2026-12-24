"""Recall@k, MRR, nDCG@k, no-answer accuracy and stale rate over labelled queries."""
import json
import math
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

QUERIES = Path(__file__).resolve().parent.parent / "data" / "queries"


def load_queries(name="visible.jsonl"):
    path = Path(name) if Path(name).exists() else QUERIES / name
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def recall_at_k(ranked, relevant, k):
    return len(set(ranked[:k]) & set(relevant)) / len(relevant)


def reciprocal_rank(ranked, relevant, k):
    for r, d in enumerate(ranked[:k], start=1):
        if d in relevant:
            return 1 / r
    return 0.0


def ndcg_at_k(ranked, relevant, k):
    dcg = sum(1 / math.log2(r + 1) for r, d in enumerate(ranked[:k], start=1) if d in relevant)
    ideal = sum(1 / math.log2(r + 1) for r in range(1, min(len(relevant), k) + 1))
    return dcg / ideal


@dataclass
class Result:
    recall: float
    mrr: float
    ndcg: float
    no_answer: float      # share of no-answer queries where the retriever returned nothing
    stale: float          # share of answerable queries with a superseded notice ranked above a relevant one
    ms_per_query: float
    n: int
    by_slice: dict = field(default_factory=dict)
    misses: list = field(default_factory=list)


def _mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def evaluate(retriever, queries, k=10):
    superseded = retriever.superseded
    per = defaultdict(lambda: defaultdict(list))
    misses = []
    t0 = time.perf_counter()
    for q in queries:
        ranked = [h["doc_id"] for h in retriever.search(q["query"], q.get("user_role", "student"), k=k)]
        rel = q["relevant"]
        slices = ("all", q.get("slice", "other"))
        if not rel:
            for s in slices:
                per[s]["no_answer"].append(1.0 if not ranked else 0.0)
            continue
        rec = recall_at_k(ranked, rel, k)
        first_rel = next((i for i, d in enumerate(ranked) if d in rel), len(ranked))
        stale = 1.0 if any(d in superseded for d in ranked[:first_rel]) else 0.0
        for s in slices:
            per[s]["recall"].append(rec)
            per[s]["mrr"].append(reciprocal_rank(ranked, rel, k))
            per[s]["ndcg"].append(ndcg_at_k(ranked, rel, k))
            per[s]["stale"].append(stale)
        if rec < 1:
            misses.append({"qid": q["qid"], "query": q["query"], "want": rel, "got": ranked[:3]})
    ms = (time.perf_counter() - t0) * 1000 / max(len(queries), 1)
    by_slice = {s: {m: _mean(v) for m, v in d.items()} | {"n": max(len(v) for v in d.values())}
                for s, d in per.items() if s != "all"}
    a = per["all"]
    return Result(_mean(a["recall"]), _mean(a["mrr"]), _mean(a["ndcg"]), _mean(a["no_answer"]),
                  _mean(a["stale"]), ms, len(queries), by_slice, misses)
