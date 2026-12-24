"""BM25, dense and hybrid retrieval over notice chunks. Decisions D3 to D5 live here."""
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import yaml

from .text import TOKENIZERS, make_chunks

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"


def load_notices(path=ROOT / "data" / "notices.jsonl"):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_config(path=ROOT / "config.yaml", overrides=None):
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    for key, value in (overrides or {}).items():
        node = cfg
        *parents, last = key.split(".")
        for p in parents:
            node = node.setdefault(p, {})
        node[last] = value
    return cfg


class BM25:
    def __init__(self, docs_tokens, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(t) for t in docs_tokens]
        self.len = [len(t) for t in docs_tokens]
        self.avg = sum(self.len) / max(len(self.len), 1)
        df = Counter(term for tf in self.tf for term in tf)
        n = len(docs_tokens)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def scores(self, query_tokens, allowed):
        out = []
        for i in allowed:
            tf, dl, s = self.tf[i], self.len[i], 0.0
            for t in query_tokens:
                f = tf.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avg))
            out.append((i, s))
        return out


class Dense:
    """multilingual-e5-small. Embeddings are cached in .cache/ so CI and reruns are fast."""

    def __init__(self, texts, model_name):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as e:
            raise SystemExit("Dense retrieval needs: pip install -r requirements-dense.txt") from e
        import numpy as np
        self.np = np
        self.model = SentenceTransformer(model_name)
        key = hashlib.sha1((model_name + "\x00".join(texts)).encode()).hexdigest()[:16]
        path = CACHE / f"emb_{key}.npy"
        if path.exists():
            self.emb = np.load(path)
        else:
            self.emb = self.model.encode([f"passage: {t}" for t in texts], normalize_embeddings=True,
                                         batch_size=32, show_progress_bar=False)
            CACHE.mkdir(exist_ok=True)
            np.save(path, self.emb)

    def scores(self, query, allowed):
        q = self.model.encode([f"query: {query}"], normalize_embeddings=True)[0]
        sims = self.emb @ q
        return [(i, float(sims[i])) for i in allowed]


def rank(scored):
    return sorted(scored, key=lambda x: -x[1])


def rrf(lists, weights, k):
    """Reciprocal rank fusion: each list gives weight / (k + rank) to every item it ranks."""
    fused = Counter()
    for lst, w in zip(lists, weights):
        for r, (i, _) in enumerate(lst, start=1):
            fused[i] += w / (k + r)
    return rank(fused.items())


class Retriever:
    def __init__(self, cfg, notices=None):
        self.cfg = cfg
        self.notices = notices or load_notices()
        self.chunks = make_chunks(self.notices, cfg)
        self.tokenize = TOKENIZERS[cfg["tokenizer"]]
        self.superseded = {n["supersedes"] for n in self.notices if n.get("supersedes")}
        kind = cfg["retriever"]
        texts = [c["text"] for c in self.chunks]
        self.bm25 = BM25([self.tokenize(t) for t in texts], **cfg.get("bm25", {})) if kind in ("bm25", "hybrid") else None
        self.dense = Dense(texts, cfg.get("dense_model", "intfloat/multilingual-e5-small")) if kind in ("dense", "hybrid") else None

    def allowed(self, user_role):
        """Permission filter BEFORE ranking. Faculty see everything; students never see faculty notices."""
        out = []
        for i, c in enumerate(self.chunks):
            n = c["notice"]
            if n["access"] == "faculty" and user_role != "faculty":
                continue
            if self.cfg.get("drop_superseded") and n["doc_id"] in self.superseded:
                continue
            out.append(i)
        return out

    def search(self, query, user_role="student", k=None):
        """Return up to k hits, one per notice: {doc_id, score, text, source, published}.
        Returns [] (abstain) when the best score is below min_score."""
        k = k or self.cfg.get("k", 10)
        allowed = self.allowed(user_role)
        kind = self.cfg["retriever"]
        if kind == "bm25":
            ranked = rank(self.bm25.scores(self.tokenize(query), allowed))
        elif kind == "dense":
            ranked = rank(self.dense.scores(query, allowed))
        else:
            h = self.cfg.get("hybrid", {})
            # Drop BM25 zero scores: a notice with no matching word has no rank to fuse.
            lexical = [x for x in rank(self.bm25.scores(self.tokenize(query), allowed)) if x[1] > 0]
            ranked = rrf([lexical,
                          rank(self.dense.scores(query, allowed))],
                         [h.get("weight_bm25", 1.0), h.get("weight_dense", 1.0)], h.get("rrf_k", 60))
        if not ranked or ranked[0][1] < self.cfg.get("min_score", 0) or ranked[0][1] <= 0:
            return []
        hits, seen = [], set()
        for i, score in ranked:
            c = self.chunks[i]
            if c["doc_id"] in seen:
                continue
            seen.add(c["doc_id"])
            n = c["notice"]
            hits.append({"doc_id": c["doc_id"], "score": round(score, 4), "text": c["text"],
                         "source": n["source"], "published": n["published"]})
            if len(hits) == k:
                break
        return hits


def load_retriever(config_path=ROOT / "config.yaml", overrides=None):
    return Retriever(load_config(config_path, overrides))
