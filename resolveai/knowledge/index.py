"""Immutable Chroma generations with atomic publication and canonical evidence."""
from datetime import date
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import re
from time import perf_counter_ns
from uuid import uuid4

from resolveai.config import settings
from resolveai.knowledge.corpus import SOURCE, load_corpus
from resolveai.knowledge.embeddings import MODEL, MODEL_FINGERPRINT, encoder

INDEX_FORMAT = 1
COLLECTION = "synthetic_policies"
DEFAULT_TOP_K = 3


class IndexUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=8)
def collection(path: Path, create=False):
    import chromadb
    from chromadb.config import Settings

    client = chromadb.PersistentClient(
        path=str(path), settings=Settings(anonymized_telemetry=False, chroma_otel_granularity="none")
    )
    if create:
        return client.create_collection(COLLECTION, embedding_function=None,
                                        configuration={"hnsw": {"space": "cosine"}})
    return client.get_collection(COLLECTION, embedding_function=None)


class Knowledge:
    def __init__(self, root: Path = settings.database.parent, corpus_path: Path = SOURCE,
                 device="auto", top_k=None):
        if top_k is None:
            top_k = int(os.environ.get("RESOLVEAI_POLICY_TOP_K", DEFAULT_TOP_K))
        if not 1 <= top_k <= 8:
            raise ValueError("Top-K must be between 1 and 8")
        if device not in {"auto", "mps", "cpu"}:
            raise ValueError("Device must be auto, mps or cpu")
        self.index = root / "policy-index"
        self.model = root / "models" / "all-MiniLM-L6-v2"
        self.corpus_path = corpus_path
        self.device = device
        self.top_k = top_k

    def policies(self):
        corpus = load_corpus(self.corpus_path)
        policies = corpus.active(date.today())
        manifest = {"format": INDEX_FORMAT, "corpus": corpus.fingerprint, "model": MODEL_FINGERPRINT,
                    "dimensions": MODEL["dimensions"], "keys": sorted(policies)}
        return policies, manifest

    def build(self):
        policies, manifest = self.policies()
        if not policies:
            raise ValueError("No effective policy revisions")
        model = encoder(self.model, self.device)
        docs = [p.citation() for p in policies.values()]
        vectors = model.encode([f"{p['title']}\n{p['passage']}" for p in docs])
        self.index.mkdir(mode=0o700, parents=True, exist_ok=True)
        generation = uuid4().hex
        path = self.index / generation
        path.mkdir(mode=0o700)
        store = collection(path, create=True)
        store.add(ids=list(policies), documents=[p["passage"] for p in docs], embeddings=vectors,
                  metadatas=[{key: p[key] for key in ("id", "topic", "version", "effective", "source")} for p in docs])
        if sorted(store.get(include=[])["ids"]) != manifest["keys"]:
            raise IndexUnavailable("Index verification failed")
        pointer = self.index / f"{generation}.tmp"
        pointer.touch(mode=0o600, exist_ok=False)
        pointer.write_text(json.dumps({**manifest, "generation": generation}))
        pointer.replace(self.index / "active.json")
        return {"passages": len(docs), "dimensions": MODEL["dimensions"], "device": model.device}

    def open(self):
        try:
            active = json.loads((self.index / "active.json").read_text())
            policies, expected = self.policies()
            generation = active.pop("generation")
            if (active != expected or not re.fullmatch(r"[a-f0-9]{32}", generation)
                    or not (self.index / generation / "chroma.sqlite3").is_file()):
                raise IndexUnavailable("Policy index is stale or missing")
            store = collection(self.index / generation)
            if sorted(store.get(include=[])["ids"]) != expected["keys"]:
                raise IndexUnavailable("Policy index contents changed")
            return store, policies
        except IndexUnavailable:
            raise
        except Exception as exc:
            raise IndexUnavailable("Policy index is unavailable") from exc

    def retrieve(self, query: str):
        start = perf_counter_ns()
        store, policies = self.open()
        try:
            model = encoder(self.model, self.device)
            results = store.query(query_embeddings=model.encode([query]), n_results=min(self.top_k, len(policies)),
                                  include=["documents", "metadatas", "distances"])
            rows = []
            for key, passage, metadata, distance in zip(
                results["ids"][0], results["documents"][0], results["metadatas"][0],
                results["distances"][0], strict=True
            ):
                if not math.isfinite(distance):
                    raise IndexUnavailable("Invalid cosine distance")
                rows.append({"key": key, **metadata, "passage": passage, "score": round(1 - distance, 6)})
            return rows, round((perf_counter_ns() - start) / 1e6, 3), model.device
        except Exception as exc:
            raise IndexUnavailable("Policy retrieval failed") from exc


def validate_evidence(rows, topics, active):
    """Scores rank candidates only. Require an exact canonical passage for each topic."""
    if not topics:
        return "missing", []
    if any(sum(policy.topic == topic for policy in active.values()) > 1 for topic in topics):
        return "conflict", []
    selected = {}
    for row in rows:
        policy = active.get(row.get("key"))
        if policy is None:
            return "conflict", []
        canonical = policy.citation()
        checked = ("id", "topic", "version", "effective", "source", "passage")
        if any(row.get(field) != canonical[field] for field in checked):
            return "conflict", []
        if policy.topic in topics:
            selected[policy.topic] = {**canonical, "score": row["score"]}
    if set(selected) != set(topics):
        return "missing", []
    return "verified", list(selected.values())
