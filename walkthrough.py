"""The landing page: the pipeline as a step-by-step journey, read from data/run_log.json.

While something is running the page refreshes every few seconds, so counts fill in live.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

import ui

LOG = Path(__file__).resolve().parent / "data" / "run_log.json"

# key, icon, short title, one plain sentence, technical note (shown only on request)
STEPS = [
    ("1_collect", "📥", "Gather",
     "We collected public reviews and posts where people talk about home services.",
     "Google Play and App Store reviews (India), Reddit posts and comments from Indian city subreddits "
     "(via the public Arctic Shift archive), YouTube comments on home-service videos. Trustpilot was skipped "
     "because its robots.txt disallows it. No logins and no usernames."),
    ("2_clean", "🧹", "Tidy up",
     "We removed copies, spam and posts with nothing to say.",
     "pandas: exact and near-duplicate removal, referral-code and repeated-character spam filters, "
     "language tagging (English / Hinglish / Hindi). Very short reviews are kept for mood counts only."),
    ("3_discover", "🧩", "Find patterns",
     "We grouped similar posts together to spot the common themes.",
     "Multilingual sentence embeddings + BERTopic clustering on a ~300-post sample; an LLM names each "
     "cluster, writes a definition and picks two quotes, then merges them into a draft codebook."),
    ("4_codebook", "✍️", "Human check",
     "Aritra read the draft themes and fixed them before anything was counted.",
     "Draft codebook reviewed by hand; every rename, merge or new theme is recorded."),
    ("5_tone_wdic", "🎭", "Read the mood",
     "We marked every post as negative, neutral or positive, and spotted people asking “who should I call?”.",
     "Tone: cardiffnlp/twitter-xlm-roberta-base-sentiment. ‘Who do I call?’: facebook/bart-large-mnli zero-shot, "
     "run on Reddit posts only: store and YouTube reviews rate a past service and don’t ask for providers "
     "(Aritra’s choice, 25 Nov)."),
    ("6_label", "🏷️", "Tag each post",
     "AI tagged each post with its theme, the service, and whether the person came back or went elsewhere.",
     "LLM structured output with 13 fields (category, expectation, trigger, repeat signal, alternative used, "
     "city, household, how they found UC, journey step, severity)."),
    ("7_score", "📊", "Rank what matters",
     "We ranked themes by how common they are, how serious, and how often they come with not coming back.",
     "Three views (bad experience / no complaint / who do I call?). Score = source-weighted frequency × "
     "severity (1–3) × repeat link (didn’t-return vs returned ratio)."),
    ("8_validate", "✅", "Check the AI",
     "We compared the AI’s tags with tags done by hand, and logged every correction.",
     "Golden set of 20 hand-labelled posts, BERTopic-vs-LLM agreement, corrections log."),
]


def _read() -> dict:
    try:
        return json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    except json.JSONDecodeError:
        return {}


def _num(key: str, s: dict) -> tuple[str, str]:
    """Big number + small caption for a step."""
    g = s.get
    try:
        if key == "1_collect" and g("total"):
            return f"{g('total'):,}", f"posts from {len(g('by_source', {}))} sources"
        if key == "2_clean" and g("clean_total"):
            return f"{g('clean_total'):,}", f"kept of {g('raw_total', 0):,}"
        if key == "3_discover" and (g("draft_themes") or g("bertopic_clusters")):
            return (f"{len(g('draft_themes'))}", "themes found") if g("draft_themes") else \
                (f"{g('bertopic_clusters')}", "groups so far")
        if key == "4_codebook" and g("final_themes"):
            return f"{g('final_themes')}", f"themes · {len(g('human_edits', []))} edits"
        if key == "5_tone_wdic" and g("tone"):
            return f"{g('who_do_i_call', 0):,}", "asking “who do I call?”"
        if key == "6_label" and g("labelled"):
            return f"{g('labelled'):,}", f"tagged" + (f" of {g('target'):,}" if g("target") else "")
        if key == "7_score" and g("top5"):
            return "Top 5", "opportunities ranked"
        if key == "8_validate" and "golden_overall" in s:
            return f"{g('golden_overall'):.0%}", "agreement with hand tags"
    except Exception:  # noqa: BLE001
        pass
    return "—", ""


def _stepper(log: dict) -> str:
    cells = []
    for i, (k, icon, title, _, _) in enumerate(STEPS, 1):
        e = log.get(k, {})
        state = {"done": "done", "running": "running", "paused": "paused", "error": "paused"}.get(e.get("status"), "todo")
        big, cap = _num(k, e.get("stats", {}))
        if state == "paused":
            cap = (cap + " · " if cap else "") + ("stopped, see note" if e.get("status") == "error" else "paused until the daily limit resets")
        if state == "running" and big == "—":
            big, cap = "…", "working on it"
        cells.append(f'<div class="uc-step {state}"><div class="uc-dot">{i}</div><div class="n">Step {i}</div>'
                     f'<div class="t">{ui.esc(title)}</div><div class="big">{ui.esc(big)}</div>'
                     f'<div class="s">{ui.esc(cap)}</div></div>')
    return f'<div class="uc-steps">{"".join(cells)}</div>'


NICE = {"play_store": "Google Play", "app_store": "App Store", "reddit": "Reddit", "youtube": "YouTube",
        "trustpilot": "Trustpilot", "investor_docs": "UC investor documents"}


def _details(key: str, s: dict):
    if key == "1_collect" and s.get("by_source"):
        ser = pd.Series({NICE.get(k, k): v for k, v in s["by_source"].items()}, name="posts").sort_values()
        st.bar_chart(ser, horizontal=True, color=ui.INK, height=220)
        rd = s.get("by_where", {}).get("reddit")
        if rd:
            st.caption("Reddit, by community")
            st.dataframe(pd.Series(rd, name="posts").sort_values(ascending=False).rename_axis("community"),
                         width="stretch", height=240)
    elif key == "2_clean" and s.get("raw_total"):
        c = st.columns(4)
        c[0].metric("Collected", f"{s['raw_total']:,}")
        c[1].metric("Copies removed", f"{s.get('dropped_duplicates', 0):,}")
        c[2].metric("Spam removed", f"{s.get('dropped_spam_or_no_signal', 0):,}")
        c[3].metric("Kept", f"{s.get('clean_total', 0):,}")
        lang = s.get("lang", {})
        if lang:
            st.caption("Languages: " + " · ".join(f"{k.title()} {v:,}" for k, v in lang.items()))
    elif key == "3_discover":
        if s.get("draft_themes"):
            st.markdown(" ".join(f'<span class="uc-badge">{ui.esc(t)}</span>' for t in s["draft_themes"]),
                        unsafe_allow_html=True)
        elif s.get("cluster_names"):
            st.write(", ".join(s["cluster_names"].values()))
    elif key == "4_codebook":
        for e in s.get("human_edits", []) or ["No changes needed."]:
            st.write("• " + e)
    elif key == "5_tone_wdic" and s.get("tone"):
        t = s["tone"]
        c = st.columns(4)
        c[0].metric("Negative", f"{t.get('negative', 0):,}")
        c[1].metric("Neutral", f"{t.get('neutral', 0):,}")
        c[2].metric("Positive", f"{t.get('positive', 0):,}")
        c[3].metric("“Who do I call?”", f"{s.get('who_do_i_call', 0):,}")
    elif key == "6_label":
        nice = {"returned": "Came back", "didnt_return": "Didn’t come back", "unknown": "Not said"}
        if s.get("repeat_signal"):
            st.caption("Did they book again?")
            st.bar_chart(pd.Series({nice.get(k, k): v for k, v in s["repeat_signal"].items()}, name="posts"),
                         horizontal=True, color=ui.ACCENT, height=160)
        if s.get("alternative_used"):
            alt = {k.replace("_", " ").capitalize(): v for k, v in s["alternative_used"].items() if k not in ("unknown", "none")}
            if alt:
                st.caption("What they used instead")
                st.bar_chart(pd.Series(alt, name="posts").sort_values(), horizontal=True, color=ui.INK, height=220)
    elif key == "7_score" and s.get("top5"):
        for i, t in enumerate(s["top5"], 1):
            st.markdown(f"**{i}.** {t.split(' (')[0]}")
    elif key == "8_validate" and s:
        c = st.columns(3)
        if "golden_overall" in s:
            c[0].metric("AI matches hand tags", f"{s['golden_overall']:.0%}")
        if "bertopic_agreement" in s:
            c[1].metric("Two methods agree", f"{s['bertopic_agreement']:.0%}")
        c[2].metric("Corrections logged", s.get("corrections", 0))


def _body():
    log = _read()
    running = [k for k, *_ in STEPS if log.get(k, {}).get("status") == "running"]
    done = sum(1 for k, *_ in STEPS if log.get(k, {}).get("status") == "done")
    st.markdown(_stepper(log), unsafe_allow_html=True)
    st.caption(f"{done} of {len(STEPS)} steps complete" + (" · live, updating every 5 seconds" if running else ""))
    for i, (k, icon, title, plain, tech) in enumerate(STEPS, 1):
        e = log.get(k, {})
        big, cap = _num(k, e.get("stats", {}))
        label = f"{icon}  Step {i} · {title}" + (f"  —  {big} {cap}" if big != "—" else "")
        with st.expander(label, expanded=bool(e) and e.get("status") == "running"):
            st.markdown(f"<p style='font-size:16px;margin:0 0 12px'>{ui.esc(plain)}</p>", unsafe_allow_html=True)
            if e.get("note"):
                st.info(e["note"])
            if not e:
                st.caption("Not run yet.")
            _details(k, e.get("stats", {}))
            for smp in e.get("samples", [])[:4]:
                meta = " · ".join(x for x in (NICE.get(smp.get("source"), smp.get("source") or ""), smp.get("note") or "") if x)
                ui.quote(smp.get("text", "")[:280], meta)
            with st.popover("How it works"):
                st.caption(tech)


def render():
    import os
    log = _read()
    live_default = any(e.get("status") == "running" for e in log.values()) or os.environ.get("UC_LIVE") == "1"
    live = st.toggle("Live", value=live_default, help="Refresh every 5 seconds while the pipeline runs")
    if live:
        st.fragment(run_every=5)(_body)()
    else:
        _body()
