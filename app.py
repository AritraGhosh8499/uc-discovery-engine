"""What brings Urban Company customers back within 90 days? A scrolling data story.

Order: the answer -> key findings -> where people go instead -> how we found it -> can you trust it -> explore.
Every number comes from files the pipeline writes into data/. Until the pipeline has run, sections show
clearly marked sample content.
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
st.set_page_config(page_title="Why customers book again · UC case study", page_icon="🏠", layout="centered")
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
        "C_who_do_i_call": "Asking “who do I call?”",
        "Bad experience": "Something went wrong", "No complaint": "Nothing went wrong",
        "Who do I call?": "Asking “who do I call?”"}
NICE_SRC = {"play_store": "Google Play review", "app_store": "App Store review", "reddit": "Reddit",
            "youtube": "YouTube comment", "trustpilot": "Trustpilot"}

REAL = bool(scores.get("top5"))
SAMPLE_TAG = '<span class="uc-sample">Sample layout · real numbers appear when the analysis finishes</span>'
top5 = scores.get("top5") or [
    {"theme_name": "Theme name appears here", "share_of_didnt_return": 0.0, "share_of_lead_view": 0.0,
     "lead_view": "Bad experience", "posts": 0, "quotes": [{"text": "A real quote from a public post will appear here.",
                                                          "source": "reddit", "url": ""}]}] * 3


def plot_style(fig, h=320):
    fig.update_layout(height=h, margin=dict(l=0, r=0, t=6, b=0), plot_bgcolor=ui.PAPER, paper_bgcolor=ui.PAPER,
                      font=dict(family="Inter", color=ui.INK, size=14), showlegend=False)
    fig.update_xaxes(showgrid=False, title=None, visible=False)
    fig.update_yaxes(showgrid=False, title=None)
    fig.update_traces(textposition="outside", cliponaxis=False)
    return fig


def pct(x) -> str:
    return f"{x:.0%}" if x else "—"


def section(eyebrow: str, title: str, takeaway: str, anchor: str = ""):
    st.markdown(f'<div class="uc-section" id="{anchor}"><div class="uc-eyebrow">{ui.esc(eyebrow)}</div>'
                f'<h2>{ui.esc(title)}</h2><p class="uc-takeaway">{ui.esc(takeaway)}</p></div>',
                unsafe_allow_html=True)


# ------------------------------------------------------------------ 1. The answer (first screen)
ui.topbar("Product case study · public data only")
t1 = top5[0]
q1 = (t1.get("quotes") or [{}])[0]
big = pct(t1.get("share_of_didnt_return")) if REAL else "—%"
s1 = run.get("1_collect", {}).get("stats", {})
n_posts = f"{s1.get('total', 0):,}" if s1.get("total") else "thousands of"
st.markdown(
    ("" if REAL else SAMPLE_TAG)
    + '<div class="uc-eyebrow">The #1 reason customers don’t book again</div>'
    + f'<div class="uc-big">{ui.esc(big)}</div>'
    + f'<div class="uc-lead">{ui.esc(t1["theme_name"])}</div>'
    + f'<div class="uc-sub">of people who said they stopped using Urban Company pointed to this. We found it by reading '
      f'{ui.esc(n_posts)} public reviews and posts about home services in India.</div>'
    + f'<div class="uc-pull">{ui.esc(q1.get("text", "")[:240])}<small>{ui.esc(NICE_SRC.get(q1.get("source"), q1.get("source", "")))}</small></div>'
    + '<a class="uc-cue" href="#findings">See what else we found ↓</a>',
    unsafe_allow_html=True)

# ------------------------------------------------------------------ 2. Key findings
section("What we found", "Five things that decide whether people come back",
        "Ranked by how often each comes up, how serious it is, and how often it appears with people not booking again.",
        "findings")
if not REAL:
    st.markdown(SAMPLE_TAG, unsafe_allow_html=True)
rows = []
for i, t in enumerate(top5[:5], 1):
    q = (t.get("quotes") or [{}])[0]
    num = pct(t.get("share_of_lead_view")) if REAL else "—%"
    lens = VIEW.get(t.get("lead_view"), t.get("lead_view", ""))
    rows.append(f'<div class="uc-find{" first" if i == 1 else ""}"><div class="num">{num}<small>of posts where<br>“{ui.esc(lens.lower())}”</small></div>'
                f'<div><h3>{i}. {ui.esc(t["theme_name"])}</h3>'
                f'<p>{t.get("posts", 0):,} posts · most often about {ui.esc(str(t.get("top_category", "—")).replace("_", " "))}</p>'
                f'<div class="q">“{ui.esc(q.get("text", "")[:200])}”</div></div></div>')
st.markdown("".join(rows), unsafe_allow_html=True)
with st.popover("How the ranking works"):
    st.caption("Score = how often the theme appears (weighted so no single source dominates) × how serious it is "
               "(1–3) × how much more often it shows up with ‘didn’t come back’ than with ‘came back’. Ideas that "
               "need discounts, pricing, memberships or changes for professionals are excluded by the brief.")

# ------------------------------------------------------------------ 3. Where they go instead
section("The silent leavers", "When a need comes up, who do people call instead?",
        "Most people who drift away never write a review. Posts asking for a recommendation show who they turn to.")
alt = pd.Series(scores.get("alternatives", {})).drop(["unknown", "none"], errors="ignore")
if len(alt):
    tot = alt.sum()
    bars = "".join(f'<div class="uc-barrow"><span>{ui.esc(k.replace("_", " ").capitalize())}</span><b>{v / tot:.0%}</b></div>'
                   f'<div class="uc-bar{" top" if i == 0 else ""}"><div style="width:{v / alt.max() * 100:.0f}%"></div></div>'
                   + ('<div class="uc-note">← the big one</div>' if i == 0 else "")
                   for i, (k, v) in enumerate(alt.sort_values(ascending=False).head(6).items()))
    st.markdown(bars, unsafe_allow_html=True)
else:
    st.markdown(SAMPLE_TAG + "".join(f'<div class="uc-barrow"><span>{k}</span><b>—</b></div><div class="uc-bar"><div style="width:{w}%;background:#D8CDBB"></div></div>'
                                     + ('<div class="uc-note">← the big one will be marked here</div>' if w == 80 else "")
                                     for k, w in (("Local provider", 80), ("Neighbour’s recommendation", 60),
                                                  ("Society WhatsApp group", 45), ("Same professional, directly", 30))),
                unsafe_allow_html=True)

# ------------------------------------------------------------------ 4. How we found it
s5 = run.get("5_tone_wdic", {}).get("stats", {})
section("How we found it", "From thousands of posts to five clear answers",
        "Eight steps, each one checked. Every number below is written by the analysis itself as it runs.", "how")
from walkthrough import render as render_walkthrough  # noqa: E402
render_walkthrough()

# ------------------------------------------------------------------ 5. Can you trust it?
section("Can you trust it?", "We checked the AI’s work by hand",
        "AI makes mistakes. So we tagged posts ourselves, compared, and fixed what it got wrong.")
corr = pd.read_csv(D / "corrections.csv") if (D / "corrections.csv").exists() else pd.DataFrame()
c = st.columns(3)
c[0].metric("AI matches hand tags", pct(golden["overall"]) if golden else "—",
            help="20 posts tagged by hand and compared with the AI's tags")
c[1].metric("Two methods agree", pct(bt["cluster_theme_agreement"]) if bt else "—",
            help="How often the grouping method and the AI put a post under the same theme")
c[2].metric("AI mistakes corrected", len(corr))
if golden and golden.get("failures"):
    with st.expander("See where the AI got it wrong"):
        st.dataframe(pd.DataFrame(golden["failures"]).rename(columns={"field": "What", "ai": "AI said",
                                                                         "human": "Human said", "text": "Post"}),
                     width="stretch", hide_index=True)
if len(corr):
    with st.expander("Corrections log"):
        st.dataframe(corr, width="stretch", hide_index=True)

# ------------------------------------------------------------------ 6. Explore
section("Explore", "Dig into the data yourself", "Filter by lens, city and service, browse every theme, or test the AI.")
tabs = st.tabs(["Try it yourself", "Three lenses", "By city & service", "All themes"])

with tabs[0]:
    st.caption("Paste any review or post about a home service. The AI tags it the same way it tagged every post here.")
    txt = st.text_area("Your text", height=120, label_visibility="collapsed",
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
                    cc = st.columns(2)
                    cc[0].metric("Theme", names.get(out.get("theme"), out.get("theme")))
                    cc[1].metric("Service", str(out.get("category", "")).replace("_", " "))
                    cc = st.columns(2)
                    cc[0].metric("Booked again?", rep.get(out.get("repeat_signal"), out.get("repeat_signal")))
                    cc[1].metric("Used instead", str(out.get("alternative_used", "")).replace("_", " "))
                    ui.quote(out.get("reason_own_words", ""), "the reason, in their words")
                    with st.expander("All fields"):
                        st.json(out)
                except Exception as e:  # noqa: BLE001
                    st.error(f"Couldn't tag that: {e}")

with tabs[1]:
    st.caption("The same themes, scored separately for unhappy posts, happy or neutral posts, and people asking for "
               "recommendations. Angry people post more, so we never let complaints drown out the rest.")
    if scores.get("per_view"):
        lens = st.segmented_control("Lens", list(scores["per_view"]), format_func=lambda v: VIEW[v],
                                    default=list(scores["per_view"])[0], label_visibility="collapsed")
        df = pd.DataFrame(scores["per_view"][lens or list(scores["per_view"])[0]])
        if len(df):
            df = df[~df.out_of_scope].head(8).iloc[::-1]
            st.plotly_chart(plot_style(px.bar(df, x="score", y="theme_name", orientation="h", text_auto=".2f",
                                              color_discrete_sequence=[ui.ACCENT2]), 340), width="stretch")
    else:
        st.info("Fills in once the posts have been ranked.")

with tabs[2]:
    if scores.get("cuts"):
        for col, label in (("category", "Service"), ("city", "City"), ("household_type", "Household")):
            rows = [{label: k.replace("_", " "), "Posts": v["n"], **{f"#{i+1}": x["theme"] for i, x in enumerate(v["top"])}}
                    for k, v in scores["cuts"].get(col, {}).items()]
            if rows:
                st.markdown(f"**{label}**")
                st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st.info("Fills in once the posts have been ranked.")

with tabs[3]:
    if themes:
        for t in themes:
            with st.expander(t["name"]):
                st.write(t["definition"])
                if t.get("quote_1"):
                    ui.quote(t["quote_1"])
    else:
        st.info("Fills in after the theme-finding step.")

st.markdown('<div class="uc-foot">Built from public posts only: Google Play, App Store, Reddit (public archive) and '
            'YouTube. No logins, no usernames. Code and every collected post are on GitHub.</div>',
            unsafe_allow_html=True)
