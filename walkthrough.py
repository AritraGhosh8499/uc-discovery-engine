"""'How this was built': a step-by-step view of the real pipeline run, read from data/run_log.json.

While the pipeline is running, the section refreshes itself every few seconds, so you can
watch counts fill in. Once every step is done it stops refreshing.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

LOG = Path(__file__).resolve().parent / "data" / "run_log.json"

STEPS = [
    ("1_collect", "Collect public posts",
     "Play Store and App Store reviews, Reddit posts and comments (public archive), YouTube comments on "
     "home-service videos, Trustpilot. No logins, no usernames."),
    ("2_clean", "Clean",
     "Drop duplicates, referral spam and no-signal posts; tag English / Hinglish / Hindi."),
    ("3_discover", "Discover themes",
     "Sentence embeddings + BERTopic cluster a ~300-post sample; the LLM names each cluster and drafts a codebook."),
    ("4_codebook", "Human review of the codebook",
     "Aritra edits the draft themes; the final codebook is frozen and every edit is recorded."),
    ("5_tone_wdic", "Tone and 'who do I call?'",
     "XLM-RoBERTa scores tone for every post; BART-MNLI flags recommendation-seeking posts (silent-churn proxy)."),
    ("6_label", "Label with the LLM",
     "Each post gets a theme plus 13 fields: category, repeat signal, alternative used, metric step, severity..."),
    ("7_score", "Split into 3 views and score",
     "Bad experience / no complaint / who do I call?  Score = frequency x severity x repeat link."),
    ("8_validate", "Validate",
     "Golden set of 20 hand-labelled posts, BERTopic-vs-LLM agreement, corrections log."),
]
ICON = {"done": "✅", "running": "⏳", None: "⚪"}


def _read() -> dict:
    try:
        return json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    except json.JSONDecodeError:
        return {}


def _headline(key: str, s: dict) -> str:
    g = s.get
    try:
        if key == "1_collect":
            return f"{g('total', 0):,} items"
        if key == "2_clean":
            return f"{g('clean_total', 0):,} kept of {g('raw_total', 0):,}"
        if key == "3_discover":
            return f"{g('bertopic_clusters', 0)} clusters → {len(g('draft_themes', []))} draft themes"
        if key == "4_codebook":
            return f"{g('final_themes', 0)} themes, {len(g('human_edits', []))} human edits"
        if key == "5_tone_wdic":
            return f"{g('who_do_i_call', 0):,} 'who do I call?' posts"
        if key == "6_label":
            return f"{g('labelled', 0):,} labelled" + (f" of {g('target'):,}" if g("target") else "")
        if key == "7_score":
            return f"{g('scored', 0):,} posts scored"
        if key == "8_validate":
            return f"golden agreement {g('golden_overall', 0):.0%}" if "golden_overall" in s else "in progress"
    except Exception:  # noqa: BLE001
        pass
    return ""


def _flow(log: dict) -> str:
    nodes = []
    for i, (k, title, _) in enumerate(STEPS):
        e = log.get(k, {})
        st_ = e.get("status")
        color = {"done": "#d1fae5", "running": "#fef3c7"}.get(st_, "#f3f4f6")
        head = _headline(k, e.get("stats", {})) if e else "not started"
        nodes.append(f'n{i} [label="{i + 1}. {title}\\n{head}", fillcolor="{color}"];')
    edges = " -> ".join(f"n{i}" for i in range(len(STEPS)))
    return ('digraph G { rankdir=LR; node [shape=box, style="rounded,filled", fontname=Helvetica, fontsize=11];'
            + " ".join(nodes) + edges + "; }")


def _details(key: str, s: dict):
    if key == "1_collect" and s.get("by_source"):
        st.bar_chart(pd.Series(s["by_source"], name="items"), horizontal=True)
        rd = s.get("by_where", {}).get("reddit")
        if rd:
            st.caption("Reddit by subreddit")
            st.dataframe(pd.Series(rd, name="items").sort_values(ascending=False), width="stretch")
    elif key == "2_clean" and s.get("raw_total"):
        c = st.columns(4)
        c[0].metric("Collected", f"{s['raw_total']:,}")
        c[1].metric("Duplicates dropped", f"{s.get('dropped_duplicates', 0):,}")
        c[2].metric("Spam / no signal", f"{s.get('dropped_spam_or_no_signal', 0):,}")
        c[3].metric("Kept", f"{s.get('clean_total', 0):,}")
        st.caption(f"Language mix: {s.get('lang', {})} · short posts kept for tone only: {s.get('low_info', 0):,}")
    elif key == "3_discover":
        if s.get("cluster_names"):
            st.write("**Clusters found by BERTopic, named by the LLM**")
            st.write(", ".join(s["cluster_names"].values()))
        if s.get("draft_themes"):
            st.write("**Draft codebook**: " + " · ".join(s["draft_themes"]))
    elif key == "4_codebook":
        for e in s.get("human_edits", []) or ["(no edits)"]:
            st.write("• " + e)
    elif key == "5_tone_wdic" and s.get("tone"):
        st.bar_chart(pd.Series(s["tone"], name="posts"))
    elif key == "6_label":
        for f in ("repeat_signal", "alternative_used", "metric_step"):
            if s.get(f):
                st.caption(f.replace("_", " "))
                st.bar_chart(pd.Series(s[f], name="posts"), horizontal=True)
    elif key == "7_score" and s.get("view_sizes"):
        st.write("**Posts per view:** " + ", ".join(f"{k.split('_', 1)[1].replace('_', ' ')}: {v}" for k, v in s["view_sizes"].items()))
        st.write("**Share of churn signal:** " + ", ".join(f"{k.split('_', 1)[1].replace('_', ' ')}: {v:.0%}" for k, v in s.get("churn_share", {}).items()))
        for i, t in enumerate(s.get("top5", []), 1):
            st.write(f"{i}. {t}")
    elif key == "8_validate" and s:
        c = st.columns(3)
        if "golden_overall" in s:
            c[0].metric("Golden-set agreement", f"{s['golden_overall']:.0%}")
        if "bertopic_agreement" in s:
            c[1].metric("BERTopic vs LLM", f"{s['bertopic_agreement']:.0%}")
        c[2].metric("Corrections logged", s.get("corrections", 0))


def _body():
    log = _read()
    running = any(e.get("status") == "running" for e in log.values())
    done = sum(1 for k, *_ in STEPS if log.get(k, {}).get("status") == "done")
    st.progress(done / len(STEPS), text=f"{done} of {len(STEPS)} steps done" + (" · running now, refreshing every 5 s" if running else ""))
    st.graphviz_chart(_flow(log))
    for i, (k, title, desc) in enumerate(STEPS, 1):
        e = log.get(k, {})
        icon = ICON.get(e.get("status"))
        head = _headline(k, e.get("stats", {})) if e else ""
        with st.expander(f"{icon}  Step {i}. {title}" + (f"  —  {head}" if head else ""), expanded=e.get("status") == "running"):
            st.caption(desc)
            if e.get("note"):
                st.info(e["note"])
            _details(k, e.get("stats", {}))
            if e.get("samples"):
                st.write("**Examples**")
                for smp in e["samples"]:
                    st.markdown(f"> {smp.get('text', '')}  \n<small>{smp.get('source', '')}"
                                + (f" · {smp['note']}" if smp.get("note") else "") + "</small>", unsafe_allow_html=True)
            if e.get("at"):
                st.caption(f"Last updated {e['at']} UTC")
    return running


def render():
    st.subheader("How this was built")
    st.caption("Every number below is written by the pipeline itself as it runs (data/run_log.json).")
    import os
    log = _read()
    live_default = any(e.get("status") == "running" for e in log.values()) or os.environ.get("UC_LIVE") == "1"
    live = st.toggle("Live refresh (every 5 s)", value=live_default)
    if live:
        st.fragment(run_every=5)(_body)()
    else:
        _body()
