import re

import streamlit as st

from resolveai.knowledge.corpus import load_corpus
from resolveai.knowledge.index import IndexUnavailable, Knowledge, validate_evidence


def show_passage(item):
    st.subheader(item["title"])
    st.text(f"{item['id']} · v{item['version']} · effective {item['effective']}")
    if "score" in item:
        st.text(f"Cosine similarity {item['score']:.4f}")
    st.text(item["passage"])
    st.code(item["source"], language=None)


def policy_page():
    knowledge = Knowledge()
    corpus = load_corpus(knowledge.corpus_path)
    active, _ = knowledge.policies()
    st.caption(f"{corpus.label} · Corpus v{corpus.corpus_version}")
    mode = st.radio("View", ["Browse policies", "Search passages"], horizontal=True)
    if mode == "Browse policies":
        for policy in corpus.policies:
            status = "Effective" if policy.key in active else "Inactive"
            with st.expander(f"{policy.title} · {policy.version} · {status}"):
                show_passage(policy.citation())
        return
    top_k = st.slider("Top-K passages", 1, 8, knowledge.top_k)
    query = st.text_input("Search synthetic policies", max_chars=1000)
    if not query.strip():
        return
    try:
        rows, elapsed, device = Knowledge(top_k=top_k).retrieve(query)
        topics = list(dict.fromkeys(row["topic"] for row in rows))
        outcome, passages = validate_evidence(rows, topics, active)
    except IndexUnavailable:
        st.warning("Policy index unavailable. Run python -m resolveai.knowledge build from the project root.")
        return
    st.text(f"Evidence {outcome} · {elapsed:.3f} ms · {device.upper()}")
    for item in passages:
        show_passage(item)


def show_evidence(state):
    outcome = state.get("evidence_status", "not_requested")
    if outcome == "not_requested":
        return
    with st.expander("Latest policy evidence", expanded=True):
        elapsed = state.get("retrieval_ms")
        device = state.get("embedding_device") or "unavailable"
        timing = f" · {elapsed:.3f} ms · {device.upper()}" if elapsed is not None else ""
        st.text(f"Evidence {outcome.replace('_', ' ')}{timing}")
        if outcome in ("verified", "missing"):
            for row in state.get("policy_candidates", []):
                if re.fullmatch(r"SYN-[A-Z]{3}-[0-9]{2}@[0-9]+\.[0-9]+\.[0-9]+", row["key"]):
                    st.text(f"{row['key']} · cosine similarity {row['score']:.4f}")
        for item in state.get("policy_evidence", []):
            show_passage(item)
