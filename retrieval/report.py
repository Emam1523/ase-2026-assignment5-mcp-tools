"""Print retrieval metrics for the current config.

    python -m retrieval.report
    python -m retrieval.report --save baseline
    python -m retrieval.report --set tokenizer=stem --compare baseline
    python -m retrieval.report --misses
"""
import argparse
import json

import yaml

from .metrics import evaluate, load_queries
from .search import ROOT, load_retriever

RESULTS = ROOT / "results"


def parse_sets(pairs):
    return {k: yaml.safe_load(v) for k, v in (p.split("=", 1) for p in pairs)}


def cell(m, key, old=None):
    """'0.77' or '0.77 (+0.01)' when an earlier run is given."""
    if key not in m:
        return "-"
    s = f"{m[key]:.2f}"
    if old and key in old:
        s += f" ({m[key] - old[key]:+.2f})"
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--queries", default="visible.jsonl")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--set", action="append", default=[], help="override a config key, e.g. tokenizer=stem")
    ap.add_argument("--save", metavar="NAME", help="save this run to results/NAME.json")
    ap.add_argument("--compare", metavar="NAME", help="show the change against results/NAME.json")
    ap.add_argument("--misses", action="store_true", help="list questions that missed their notice")
    args = ap.parse_args()

    r = evaluate(load_retriever(args.config, parse_sets(args.set)), load_queries(args.queries), k=args.k)
    now = {"recall": r.recall, "mrr": r.mrr, "no_answer": r.no_answer, "stale": r.stale}
    old = json.loads((RESULTS / f"{args.compare}.json").read_text()) if args.compare else None
    base, base_slices = (old["all"], old["by_slice"]) if old else (None, {})

    if args.set:
        print("settings:", " ".join(args.set))
    print(f"questions {r.n}   Recall@{args.k} {cell(now, 'recall', base)}   MRR {cell(now, 'mrr', base)}   "
          f"no-answer {cell(now, 'no_answer', base)}   stale {cell(now, 'stale', base)}   {r.ms_per_query:.1f} ms/query\n")
    w = 16 if old else 9
    print(f"{'slice':<16}{'n':>4}{'recall':>{w}}{'MRR':>{w}}")
    for s, m in sorted(r.by_slice.items()):
        if "recall" in m:
            o = base_slices.get(s)
            print(f"{s:<16}{m['n']:>4}{cell(m, 'recall', o):>{w}}{cell(m, 'mrr', o):>{w}}")
    print("\nrecall = share of questions whose notice is in the top 10.  MRR = how near the top (1.0 = always first).")
    print("no-answer = share of no-answer questions where search returned nothing.  stale = an old, replaced notice came first.")

    if args.misses:
        print("\nmisses:")
        for x in r.misses:
            print(f"  {x['qid']}  {x['query']}\n      want {x['want']}  got {x['got']}")
    if args.save:
        RESULTS.mkdir(exist_ok=True)
        out = RESULTS / f"{args.save}.json"
        out.write_text(json.dumps({"settings": args.set, "all": now, "ms_per_query": r.ms_per_query,
                                   "by_slice": r.by_slice}, ensure_ascii=False, indent=2))
        print(f"\nsaved to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
