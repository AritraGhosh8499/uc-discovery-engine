"""Public dashboard: what brings Urban Company customers back within 90 days?

Reads what the pipeline writes into data/. The "Try it" tab tags pasted text live with the
configured LLM (GROQ_API_KEY etc. in Streamlit secrets).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import ui

ROOT = Path(__file__).resolve().parent
D = ROOT / "data"
st.set_page_config(page_title="UC Repeat Booking Discovery", page_icon="🏠", layout="wide")
ui.inject()


def jload(name, default=None):
    p = D / name
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default
    except json.JSONDecodeError:
        return default


run = jload("run_log.json", {})
scores = jload("scores.json", {})
golden = jload("golden_report.json")
bt = jload("bertopic_agreement.json")
book = jload("codebook.json") or jload("codebook_draft.json") or {}
themes = book.get("codebook", book).get("themes", []) if book else []
VIEW = {"A_bad_experience": "Something went wrong", "B_no_complaint": "Nothing went wrong",
        "C_who_do_i_call": "Asking “who do I call?”"}


def plot_style(fig, h=320):
    fig.update_layout(height=h, margin=dict(l=0, r=0, t=10, b=0), plot_bgcolor="white", paper_bgcolor="white",
                      font=dict(family="Inter", color=ui.INK), showlegend=False)
    fig.update_xaxes(showgrid=False, title=None)
    fig.update_yaxes(showgrid=False, title=None)
    return fig


ui.topbar("Product case study · public data only")
ui.hero("Why do some customers book again, and others don’t?",
        "We read thousands of public reviews and posts about home services in India to find what brings "
        "Urban Company customers back within 90 days, and what quietly sends them elsewhere.")

s1 = run.get("1_collect", {}).get("stats", {})
s2 = run.get("2_clean", {}).get("stats", {})
s5 = run.get("5_tone_wdic", {}).get("stats", {})
top1 = scores.get("top5", [{}])[0].get("theme_name") if scores.get("top5") else None
ui.kpis([
    (f"{s1.get('total', 0):,}" if s1 else "—", "public posts collected"),
    (f"{len(s1.get('by_source', {}))}" if s1 else "—", "sources"),
    (f"{s5.get('who_do_i_call', 0):,}" if s5 else "—", "people asking “who do I call?”"),
    (top1 or "—", "biggest opportunity"),
])

tabs = st.tabs(["How we got here", "Biggest opportunities", "Three lenses", "By city & service",
                "What people use instead", "Themes", "Can you trust it?", "Try it yourself"])

with tabs[0]:
    from walkthrough import render as render_walkthrough
    render_walkthrough()
    with st.expander("Why look at posts through three lenses?"):
        st.markdown(
            "- **Angry people post more.** If we just counted complaints, they would look bigger than they are. "
            "So unhappy posts are counted separately instead of drowning out everything else.\n"
            "- **Many people drift away even when nothing went wrong.** Happy and neutral posts show those reasons.\n"
            "- **People who quietly leave rarely write reviews.** Posts asking *“can anyone recommend a good "
            "plumber?”* show the moment a need comes up and who people turn to instead.")

with tabs[1]:
    st.markdown("## The five biggest opportunities")
    st.caption("Ranked by how often a theme comes up, how serious it is, and how often it appears with people "
               "not booking again. Ideas that need discounts, price changes, memberships or changes for "
               "professionals are left out, because the brief rules them out.")
    if not scores.get("top5"):
        st.info("This fills in once the posts have been tagged and ranked.")
    else:
        for i, t in enumerate(scores["top5"], 1):
            with st.container(border=True):
                c1, c2 = st.columns([3, 2])
                c1.markdown(f"<div style='font-size:13px;color:{ui.MUTED};font-weight:700'>#{i}</div>"
                            f"<div style='font-size:22px;font-weight:800'>{ui.esc(t['theme_name'])}</div>",
                            unsafe_allow_html=True)
                c1.markdown(f'<span class="uc-badge accent">{ui.esc(t["lead_view"])}</span>'
                            f'<span class="uc-badge">{t["posts"]} posts</span>'
                            f'<span class="uc-badge">{ui.esc(str(t.get("top_category", "")).replace("_", " "))}</span>',
                            unsafe_allow_html=True)
                for q in t.get("quotes", [])[:2]:
                    with c2:
                        ui.quote(q["text"][:220], q["source"].replace("_", " "))
        cs = pd.DataFrame({"lens": [VIEW[k] for k in scores["churn_share"]], "share": list(scores["churn_share"].values())})
        st.markdown("#### Where the signs of not coming back show up")
        st.plotly_chart(plot_style(px.bar(cs, x="share", y="lens", orientation="h", text_auto=".0%",
                                          color_discrete_sequence=[ui.ACCENT]), 220), width="stretch")

with tabs[2]:
    st.markdown("## Three lenses")
    st.caption("The same themes, scored separately for unhappy posts, happy or neutral posts, and people asking "
               "for recommendations.")
    if scores:
        cols = st.columns(3)
        for col, (v, rows) in zip(cols, scores["per_view"].items()):
            with col:
                st.markdown(f"#### {VIEW[v]}")
                df = pd.DataFrame(rows)
                if len(df):
                    df = df[~df.out_of_scope].head(6)
                    st.plotly_chart(plot_style(px.bar(df.iloc[::-1], x="score", y="theme_name", orientation="h",
                                                      color_discrete_sequence=[ui.INK]), 280), width="stretch")
    else:
        st.info("This fills in once the posts have been ranked.")

with tabs[3]:
    st.markdown("## By city, service and household")
    if scores:
        for col, label in (("category", "Service"), ("city", "City"), ("household_type", "Household")):
            st.markdown(f"#### {label}")
            rows = [{label: k.replace("_", " "), "Posts": v["n"], **{f"#{i+1}": x["theme"] for i, x in enumerate(v["top"])}}
                    for k, v in scores["cuts"].get(col, {}).items()]
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st.info("This fills in once the posts have been ranked.")

with tabs[4]:
    st.markdown("## When a need comes up, who do people call?")
    st.caption("From posts where people ask for a recommendation. These are often people who never write a review.")
    if scores.get("alternatives"):
        alt = pd.Series(scores["alternatives"]).drop(["unknown", "none"], errors="ignore")
        alt.index = [i.replace("_", " ").capitalize() for i in alt.index]
        st.plotly_chart(plot_style(px.bar(alt.sort_values(), orientation="h",
                                          color_discrete_sequence=[ui.ACCENT]), 360), width="stretch")
    else:
        st.info("This fills in once the posts have been tagged.")

with tabs[5]:
    st.markdown("## The themes")
    st.caption("Found by grouping similar posts, then checked and edited by hand.")
    if themes:
        for t in themes:
            with st.expander(t["name"]):
                st.write(t["definition"])
                if t.get("quote_1"):
                    ui.quote(t["quote_1"])
    else:
        st.info("This fills in after the theme-finding step.")

with tabs[6]:
    st.markdown("## Can you trust it?")
    st.caption("AI makes mistakes, so we checked its work.")
    c = st.columns(3)
    c[0].metric("AI matches hand tags", f"{golden['overall']:.0%}" if golden else "—",
                help="20 posts tagged by hand, compared with the AI's tags")
    c[1].metric("Two methods agree", f"{bt['cluster_theme_agreement']:.0%}" if bt else "—",
                help="How often the grouping method and the AI put a post under the same theme")
    corr = pd.read_csv(D / "corrections.csv") if (D / "corrections.csv").exists() else pd.DataFrame()
    c[2].metric("AI mistakes corrected", len(corr))
    if golden and golden.get("failures"):
        st.markdown("#### Where the AI got it wrong")
        st.dataframe(pd.DataFrame(golden["failures"]).rename(columns={"field": "What", "ai": "AI said",
                                                                         "human": "Human said", "text": "Post"}),
                     width="stretch", hide_index=True)
    if len(corr):
        st.markdown("#### Corrections log")
        st.dataframe(corr, width="stretch", hide_index=True)
    with st.popover("How it works"):
        st.caption("Golden set: 20 posts stratified across the three lenses, hand-labelled, compared field by field. "
                   "BERTopic-vs-LLM: share of sampled posts whose LLM theme is one of the themes built from their "
                   "BERTopic cluster (plus adjusted Rand index).")

with tabs[7]:
    st.markdown("## Try it yourself")
    st.caption("Paste any review or post about a home service. The AI tags it the same way it tagged every post here.")
    txt = st.text_area("Your text", height=130, label_visibility="collapsed",
                       placeholder="e.g. AC service was fine but the technician gave me his number, now I just "
                                   "WhatsApp him directly")
    if st.button("Tag it", type="primary") and txt.strip():
        for k in ("UC_LLM_PROVIDER", "UC_MODEL", "GROQ_API_KEY", "XAI_API_KEY", "ANTHROPIC_API_KEY"):
            try:
                if k in st.secrets:
                    os.environ[k] = str(st.secrets[k])
            except Exception:  # noqa: BLE001  no secrets file locally
                pass
        from engine import llm as _llm
        if not _llm._env(_llm.PROVIDERS[_llm.PROVIDER]["key"]):
            st.error("Live tagging isn't switched on here yet.")
        else:
            from engine.label import label_one
            with st.spinner("Reading…"):
                try:
                    out = label_one(txt[:2500])
                    names = {t["id"]: t["name"] for t in themes}
                    rep = {"returned": "Came back", "didnt_return": "Didn’t come back", "unknown": "Not said"}
                    c = st.columns(4)
                    c[0].metric("Theme", names.get(out.get("theme"), out.get("theme")))
                    c[1].metric("Service", str(out.get("category", "")).replace("_", " "))
                    c[2].metric("Booked again?", rep.get(out.get("repeat_signal"), out.get("repeat_signal")))
                    c[3].metric("Used instead", str(out.get("alternative_used", "")).replace("_", " "))
                    ui.quote(out.get("reason_own_words", ""), "the reason, in their words")
                    with st.expander("All fields"):
                        st.json(out)
                except Exception as e:  # noqa: BLE001
                    st.error(f"Couldn't tag that: {e}")
