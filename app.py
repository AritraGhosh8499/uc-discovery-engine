"""Public dashboard: UC repeat-booking discovery engine.

Reads the files the pipeline writes into data/ and shows them. The "Try it" tab labels
pasted text live with the configured LLM (GROQ_API_KEY etc. in Streamlit secrets).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
D = ROOT / "data"
st.set_page_config(page_title="UC Repeat-Booking Discovery Engine", layout="wide")


def jload(name, default=None):
    p = D / name
    return json.loads(p.read_text()) if p.exists() else default


clean_log = jload("clean_log.json", {})
scores = jload("scores.json", {})
golden = jload("golden_report.json")
bt = jload("bertopic_agreement.json")
book = jload("codebook.json") or jload("codebook_draft.json") or {}
themes = book.get("codebook", book).get("themes", []) if book else []

st.title("What brings Urban Company customers back within 90 days?")
st.caption("An AI discovery engine over public feedback. Goal metric: share of customers who complete another "
           "core-category booking within 90 days of a completed booking (InstaHelp excluded).")

tabs = st.tabs(["How it works", "Top opportunities", "Three views", "Cuts", "Who do I call?",
                "Codebook", "Evidence Log", "Try it live"])

with tabs[0]:
    st.graphviz_chart("""
    digraph G { rankdir=LR; node [shape=box, style="rounded,filled", fillcolor="#eef2ff", fontname=Helvetica];
      A [label="1. Collect\\nPlay Store · App Store · Reddit\\nYouTube · investor docs"];
      B [label="2. Clean\\ndedupe · spam · Hinglish"];
      C [label="3a. Discover themes\\nBERTopic + LLM\\n(human-reviewed codebook)"];
      D [label="3b. Label every post\\ntone · who-do-I-call · 13 fields"];
      E [label="4. Split into 3 views\\nbad experience · no complaint\\nwho do I call?"];
      F [label="5. Score\\nfrequency x severity x repeat link"];
      G [label="6. Validate\\ngolden set · BERTopic agreement\\ncorrections log"];
      A->B->C->D->E->F->G; }""")
    c1, c2, c3 = st.columns(3)
    c1.metric("Items collected", f"{clean_log.get('raw_total', 0):,}")
    c2.metric("After cleaning", f"{clean_log.get('clean_total', 0):,}")
    c3.metric("Scored with full labels", f"{scores.get('n_scored', 0):,}")
    if clean_log:
        src = pd.DataFrame({"raw": clean_log.get("raw_by_source", {}), "clean": clean_log.get("clean_by_source", {})}).fillna(0).astype(int)
        st.subheader("Sources and volume")
        st.dataframe(src, width="stretch")
        st.caption(f"Dropped {clean_log.get('dropped_duplicates', 0)} duplicates and "
                   f"{clean_log.get('dropped_spam_or_no_signal', 0)} spam / no-signal items. "
                   f"Language mix: {clean_log.get('lang', {})}")
    st.subheader("Why three views?")
    st.markdown(
        "- **Negativity bias.** Angry people post more, so complaints look bigger than they are. Negative posts are "
        "kept but scored in their own view, so they can't drown out the rest.\n"
        "- **No-complaint drift.** Many customers simply don't come back even though nothing went wrong. "
        "The neutral/positive view surfaces those reasons.\n"
        "- **Silent churn.** People who quietly stopped using UC rarely review it. Posts asking *\"who do I call for "
        "a plumber?\"* show the need arising and what people turn to instead.")

with tabs[1]:
    if not scores:
        st.info("Scores not computed yet.")
    else:
        st.subheader("Top 5 opportunity areas")
        st.caption("Score = weighted frequency x severity (1-3) x repeat link, combined across views by each view's "
                   "share of churn signal. Themes that need discounts, pricing, memberships or professional-pay "
                   "changes are excluded from this table (still shown in Three views).")
        top = pd.DataFrame(scores["top5"])
        show = top[["theme_name", "combined_score", "lead_view", "posts", "severity", "repeat_link",
                    "top_category", "top_alternative"]]
        st.dataframe(show, width="stretch", hide_index=True)
        for t in scores["top5"]:
            with st.expander(f"{t['theme_name']}: example quotes"):
                for q in t["quotes"]:
                    st.markdown(f"> {q['text']}  \n— *{q['source']}*" + (f" · [link]({q['url']})" if q.get("url") else ""))
        st.subheader("Each view's share of the churn signal")
        cs = pd.DataFrame({"view": ["Bad experience", "No complaint", "Who do I call?"],
                           "share": list(scores["churn_share"].values())})
        st.plotly_chart(px.bar(cs, x="share", y="view", orientation="h", text_auto=".0%"), width="stretch")

with tabs[2]:
    if scores:
        names = {"A_bad_experience": "Bad experience (negative tone)",
                 "B_no_complaint": "No complaint (neutral / positive)", "C_who_do_i_call": "Who do I call? (silent churn proxy)"}
        for v, rows in scores["per_view"].items():
            st.subheader(names[v])
            df = pd.DataFrame(rows)
            if len(df):
                st.dataframe(df[["theme_name", "n", "freq", "severity", "repeat_link", "score", "out_of_scope"]],
                             width="stretch", hide_index=True)

with tabs[3]:
    if scores:
        for col, label in (("category", "Category"), ("city", "City"), ("household_type", "Household")):
            st.subheader(f"Top themes by {label.lower()}")
            rows = [{label: k, "posts": v["n"], **{f"#{i+1}": x["theme"] for i, x in enumerate(v["top"])}}
                    for k, v in scores["cuts"].get(col, {}).items()]
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

with tabs[4]:
    if scores:
        st.markdown("What people with a home-service need turn to, from recommendation-seeking posts.")
        alt = pd.Series(scores.get("alternatives", {})).drop(["unknown"], errors="ignore")
        st.plotly_chart(px.bar(alt.sort_values(), orientation="h", labels={"value": "posts", "index": ""}),
                        width="stretch")

with tabs[5]:
    if themes:
        st.dataframe(pd.DataFrame(themes)[["id", "name", "driver_type", "severity_hint", "definition", "not_this"]],
                     width="stretch", hide_index=True)

with tabs[6]:
    st.subheader("Golden set")
    if golden:
        st.metric("Overall agreement with hand labels", f"{golden['overall']:.0%}",
                  help=f"{golden['n_items']} items hand-labelled")
        st.dataframe(pd.Series(golden["per_field_agreement"], name="agreement"), width="stretch")
        st.markdown("**Where the engine disagreed with the human label**")
        st.dataframe(pd.DataFrame(golden["failures"]), width="stretch", hide_index=True)
    else:
        st.info("Golden set not scored yet.")
    st.subheader("BERTopic vs LLM themes")
    if bt:
        c1, c2, c3 = st.columns(3)
        c1.metric("Cluster-to-theme agreement", f"{bt['cluster_theme_agreement']:.0%}")
        c2.metric("Adjusted Rand index", bt["adjusted_rand"])
        c3.metric("Normalised mutual info", bt["nmi"])
    st.subheader("Corrections log")
    p = D / "corrections.csv"
    if p.exists():
        st.dataframe(pd.read_csv(p), width="stretch", hide_index=True)

with tabs[7]:
    st.markdown("Paste any review or post. It is labelled with the same codebook and schema as the dataset.")
    st.caption("The batch pipeline uses XLM-RoBERTa for tone and BART-MNLI for the who-do-I-call flag; this live "
               "box uses the LLM for every field to stay within free hosting limits.")
    txt = st.text_area("Text", height=140, placeholder="e.g. AC service was fine but the guy gave me his number, "
                       "now I just WhatsApp him directly")
    if st.button("Label it", type="primary") and txt.strip():
        for k in ("UC_LLM_PROVIDER", "UC_MODEL", "GROQ_API_KEY", "XAI_API_KEY", "ANTHROPIC_API_KEY"):
            try:
                if k in st.secrets:
                    os.environ[k] = str(st.secrets[k])
            except Exception:  # noqa: BLE001  no secrets file locally
                pass
        from engine import llm as _llm
        if not os.environ.get(_llm.PROVIDERS[_llm.PROVIDER]["key"]):
            st.error("Live labelling is not configured (no API key).")
        else:
            from engine.label import label_one
            with st.spinner("Labelling..."):
                try:
                    out = label_one(txt[:2500])
                    names = {t["id"]: t["name"] for t in themes}
                    out["theme_name"] = names.get(out.get("theme"), out.get("theme"))
                    st.json(out)
                except Exception as e:  # noqa: BLE001
                    st.error(f"Could not label: {e}")
