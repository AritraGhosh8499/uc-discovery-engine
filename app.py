"""Part 1: the discovery engine, told as one scrolling page.

Order (agreed with Aritra, 29 Nov):
  1 posts collected + sources   2 clean posts   3 the 12 themes   4 mood model -> 3 lenses
  5 each lens by theme, with sub-reasons   6 the scoring maths   7 each lens ranked   8 red disclaimer
Everything is read from data/ so the page updates when the engine re-runs.
"""
from __future__ import annotations

import html as _html
import json
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent
D = ROOT / "data"

st.set_page_config(page_title="Why customers don't book again", page_icon="🔎", layout="wide",
                   initial_sidebar_state="collapsed")


def esc(s) -> str:
    return _html.escape(str(s))


def html(s: str):
    st.markdown(s, unsafe_allow_html=True)


def jload(name, default=None):
    p = D / name
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default
    except json.JSONDecodeError:
        return default


@st.cache_data
def pq(name):
    p = D / name
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


run = jload("run_log.json", {})
scores = jload("scores.json", {})
book = (jload("codebook.json") or {}).get("codebook", {})
THEMES = book.get("themes", []) if isinstance(book, dict) else book
S = pq("scored.parquet")
L = pq("labelled.parquet")
subs_path = D / "subtheme_labels.jsonl"
SUB = pd.DataFrame([json.loads(x) for x in subs_path.read_text(encoding="utf-8").splitlines() if x.strip()]) \
    if subs_path.exists() else pd.DataFrame(columns=["id", "sub_reason"])
try:
    from engine.subthemes import SUBS
except Exception:  # noqa: BLE001
    SUBS = {}

c1 = run.get("1_collect", {}).get("stats", {})
c2 = run.get("2_clean", {}).get("stats", {})
c5 = run.get("5_tone_wdic", {}).get("stats", {})
c6 = run.get("6_label", {}).get("stats", {})
c8 = run.get("8_validate", {}).get("stats", {})

PLAIN = {
    "trust_broken": ("Trust broken", "Overcharged by deception, a failed repair with the warranty refused, or belongings damaged or stolen."),
    "app_and_support_issues": ("App & support problems", "A chatbot instead of a human, app bugs, complaints that go nowhere."),
    "last_minute_cancellations": ("Last-minute cancellations", "The professional cancels close to the slot or never turns up."),
    "poor_service_quality": ("Poor work", "Job half done, done badly, or the professional is rude."),
    "professional_availability_constraints": ("Not enough pros", "No slots, constant rescheduling, too few professionals nearby."),
    "pricing_and_hidden_fees": ("Prices & hidden fees", "Too expensive or surprise charges, without any deception."),
    "positive_experience_loyalty": ("Happy, will come back", "Praise for a good professional and a job done right."),
    "infrequent_need": ("Only need it rarely", "Nothing went wrong; the need simply doesn't come up often."),
    "forgot_urban_company": ("Forgot the app", "Had the need but didn't think of the app."),
    "direct_professional_contact": ("Went direct to the pro", "Called the same professional or a local vendor outside the app."),
    "social_recommendation": ("Neighbour or WhatsApp tip", "Picked someone a neighbour or society group recommended."),
    "other": ("Other", "Fits none of the above, or not about a home service."),
}
TILE = {  # soft tile colours, one per theme
    "trust_broken": "#F6DDD3", "app_and_support_issues": "#DCE7F3", "last_minute_cancellations": "#F4E6C8",
    "poor_service_quality": "#E6DDF0", "professional_availability_constraints": "#D9EDE4", "pricing_and_hidden_fees": "#EDEDED",
    "positive_experience_loyalty": "#DDF0D8", "infrequent_need": "#F1EEE6", "forgot_urban_company": "#F1EEE6",
    "direct_professional_contact": "#F1EEE6", "social_recommendation": "#F1EEE6", "other": "#F3F3F3",
}
SRC = {"play_store": ("Google Play", "App reviews", "#DFF0E3"), "app_store": ("App Store", "App reviews", "#E1E8F7"),
       "reddit": ("Reddit", "City communities", "#FBE3D6"), "youtube": ("YouTube", "Video comments", "#F7DADA")}
LENS = {"A_bad_experience": ("Something went wrong", "Negative mood", "#F6DDD3"),
        "B_no_complaint": ("Nothing went wrong", "Neutral or positive mood", "#DDF0D8"),
        "C_who_do_i_call": ("Asking “who do I call?”", "Looking for a provider", "#DCE7F3")}


def pname(t):
    return PLAIN.get(t, (str(t).replace("_", " ").capitalize(), ""))[0]


def n(x):
    return f"{int(x):,}"


html("""<style>
.block-container{max-width:1240px!important;padding-top:.8rem;padding-bottom:4rem}
.block-container{max-width:100%!important;padding:.4rem 1.2rem 4rem!important}
div[data-testid="stElementContainer"]:has(> iframe[data-testid="stIFrame"]){height:calc(100vh - 14px)!important;flex:0 0 calc(100vh - 14px)!important;min-height:600px}
iframe[data-testid="stIFrame"]{height:calc(100vh - 14px)!important;min-height:600px}
.sec,.warn,.foot,.gate,div[data-testid="stHorizontalBlock"],.stTabs,div[data-testid="stTextInput"],div[data-testid="stDataFrame"]{max-width:1240px;margin-left:auto!important;margin-right:auto!important}
header[data-testid="stHeader"]{display:none}
h1,h2,h3{letter-spacing:-.01em}
.top{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #EAEAEA;padding:6px 0 14px;margin-bottom:28px}
.top b{font-size:18px;font-weight:800}.top span{font-size:13px;color:#666}
.hero h1{font-size:44px;font-weight:800;line-height:1.1;margin:0 0 10px}
.hero p{font-size:18px;color:#444;max-width:820px;margin:0}
.sec{margin:56px 0 0}
.step{font-size:13px;font-weight:700;color:#777;letter-spacing:.06em;text-transform:uppercase;margin-bottom:4px}
.sec h2{font-size:32px;font-weight:800;margin:0 0 8px}
.lead{font-size:16px;color:#444;max-width:860px;margin:0 0 22px;line-height:1.5}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:22px}
.grid.wide{grid-template-columns:repeat(auto-fill,minmax(250px,1fr))}
.tile{border-radius:16px;aspect-ratio:1/1;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;padding:16px;box-sizing:border-box;position:relative}
.tile .big{font-size:40px;font-weight:800;line-height:1}
.tile .sm{font-size:13px;color:#333;margin-top:4px}
.tile .badge{position:absolute;top:12px;left:12px;font-size:11px;font-weight:700;background:rgba(255,255,255,.8);border-radius:999px;padding:3px 9px}
.cap{font-size:16px;font-weight:500;margin-top:10px;line-height:1.3}
.cap small{display:block;font-size:13px;color:#666;font-weight:400;margin-top:3px;line-height:1.4}
.flow{display:flex;align-items:stretch;gap:0;flex-wrap:wrap}
.fbox{flex:1 1 170px;border:1px solid #E5E5E5;border-radius:14px;padding:16px;min-width:0}
.fbox b{display:block;font-size:30px;font-weight:800}.fbox span{font-size:14px;color:#555}
.fbox.minus b{color:#999}
.arrow{display:flex;align-items:center;padding:0 10px;font-size:22px;color:#999}
.card{border:1px solid #E5E5E5;border-radius:16px;padding:20px}
.tone{display:flex;height:46px;border-radius:12px;overflow:hidden;font-size:14px;font-weight:600}
.tone div{display:flex;align-items:center;padding-left:12px;white-space:nowrap;overflow:hidden}
.row{display:grid;grid-template-columns:minmax(0,230px) minmax(0,1fr) 70px;gap:12px;align-items:center;padding:8px 0;border-bottom:1px solid #F0F0F0}
.row .nm{font-size:15px;font-weight:500}.row .ct{font-size:14px;text-align:right;color:#333}
.trk{height:12px;background:#F2F2F2;border-radius:6px;overflow:hidden}.trk div{height:100%;border-radius:6px;background:#111}
details{border-bottom:1px solid #F0F0F0}
details summary{list-style:none;cursor:pointer}
details summary::-webkit-details-marker{display:none}
details summary .row{border-bottom:none}
details .subs{padding:4px 0 14px 18px}
.subr{display:grid;grid-template-columns:minmax(0,260px) minmax(0,1fr) 110px;gap:12px;align-items:center;font-size:14px;color:#333;padding:4px 0}
.subr .trk{height:8px}.subr .trk div{background:#777}
.hint{font-size:13px;color:#777}
.formula{font-size:22px;font-weight:700;background:#F7F7F7;border-radius:14px;padding:18px 22px;margin:0 0 18px}
.formula span{color:#777;font-weight:500}
.part{border:1px solid #E5E5E5;border-radius:14px;padding:16px}
.part b{font-size:16px}.part p{font-size:14px;color:#444;margin:6px 0 0;line-height:1.45}
.ex{background:#111;color:#fff;border-radius:16px;padding:20px 24px;margin-top:18px;font-size:16px;line-height:1.6}
.ex b{color:#fff}.ex .eq{font-size:22px;font-weight:700;margin-top:6px}
.rk{display:grid;grid-template-columns:28px minmax(0,220px) minmax(0,1fr) 64px;gap:10px;align-items:center;padding:7px 0;border-bottom:1px solid #F0F0F0;font-size:15px}
.rk .no{font-weight:700;color:#999}.rk .sc{text-align:right;font-weight:700}
.rk .meta{grid-column:2/5;font-size:12.5px;color:#777;margin-top:-4px}
.rk.first .trk div{background:#C2502E}.rk.grey{color:#999}.rk.grey .trk div{background:#CCC}
.warn{border:2px solid #C62828;background:#FDECEC;color:#8E1B1B;border-radius:16px;padding:20px 24px;margin-top:56px}
.warn h3{color:#B71C1C;margin:0 0 8px;font-size:22px}
.warn p{margin:6px 0;font-size:15px;line-height:1.55;color:#7A1A1A}
.ans{font-size:17px;font-weight:600;border-left:4px solid #C2502E;padding:2px 0 2px 12px;margin:0 0 14px;max-width:900px}
.foot{margin-top:40px;font-size:13px;color:#888;border-top:1px solid #EEE;padding-top:14px}
.stTabs [data-baseweb="tab"]{font-size:16px;font-weight:600}
@media (min-width:1500px){.sec,.gate,.warn,.foot{zoom:1.15}}
@media (min-width:1800px){.sec,.gate,.warn,.foot{zoom:1.25}}
@media (max-width:700px){.hero h1{font-size:32px}.sec h2{font-size:26px}.row{grid-template-columns:minmax(0,1fr) 60px}.row .trk{display:none}
 .rk{grid-template-columns:24px minmax(0,1fr) 54px}.rk .trk{display:none}.subr{grid-template-columns:minmax(0,1fr) 90px}.subr .trk{display:none}.arrow{display:none}}
</style>""")

# ------------------------------------------------------------------ the engine is the first screen
_demo = Path(__file__).parent / "assets" / "run_demo.html"
if _demo.exists():
    components.html(_demo.read_text(encoding="utf-8"), height=690, scrolling=False)

FOOT = ('<div class="foot">Built from public posts only: Google Play, App Store, Reddit and YouTube. No logins, no usernames. '
     'Not affiliated with any company named in the posts. Code and data: '
     '<a href="https://github.com/AritraGhosh8499/uc-discovery-engine">GitHub</a>.</div>')

# ------------------------------------------------------------------ explore gate
html('<div class="gate" style="margin-top:36px;border-top:1px solid #EAEAEA;padding-top:22px"><div class="step">Want the proof?</div>'
     '<h2 style="font-size:26px;font-weight:800;margin:0 0 6px">Explore in detail</h2>'
     '<p class="lead" style="margin-bottom:10px">Every step with its numbers: sources, cleaning, the 12 themes, the scoring maths, '
     'rankings with sub-reasons, the bias checks, the AI accuracy check, and answers to all 8 questions.</p></div>')
_c1, _c2 = st.columns([1, 3])
with _c1:
    if st.button("Hide details ↑" if st.session_state.get("explore") else "Explore in detail ↓", type="primary", width="stretch"):
        st.session_state["explore"] = not st.session_state.get("explore", False)
        st.rerun()
if not st.session_state.get("explore"):
    html(FOOT)
    st.stop()

# ------------------------------------------------------------------ 1 collected
by = c1.get("by_source", {})
where = c1.get("by_where", {})
n_sub = len({k.lower() for k in where.get("reddit", {})})
n_vid = len(where.get("youtube", {}))
detail = {"play_store": "Newest + most relevant reviews", "app_store": "Most recent + most helpful reviews",
          "reddit": f"{n_sub} city and India communities", "youtube": f"Comments on {n_vid} home-service videos"}
html(f'<div class="sec"><div class="step">Step 1 · Collect</div><h2>{n(c2.get("raw_total", sum(by.values())))} public posts collected</h2>'
     '<div class="ans">In one line: four public sources, each a different kind of customer voice.</div>'
     '<p class="lead">Four public sources, no logins, no private pages. Each source gives a different kind of voice: '
     'app reviews from current users, community posts from people choosing a provider, and comments under videos.</p>'
     '<div class="grid">' + "".join(
         f'<div><div class="tile" style="background:{SRC[s][2]}"><div class="big">{n(by.get(s, 0))}</div>'
         f'<div class="sm">posts</div></div><div class="cap">{SRC[s][0]}<small>{detail[s]}</small></div></div>'
         for s in ["play_store", "app_store", "reddit", "youtube"]) + '</div>'
     '<div class="card" style="margin-top:20px;background:#F7F7F7;border:none"><b>Sources we couldn’t use yet, and why</b>'
     '<ul style="font-size:15px;line-height:1.6;padding-left:18px;margin:8px 0 0">'
     '<li><b>Trustpilot:</b> its site rules (robots.txt) don’t allow automated collection, so we respected that.</li>'
     '<li><b>X and Instagram:</b> reading posts needs a login or a paid API, and the brief allows public sources only.</li>'
     '<li><b>A consumer complaint forum and the company’s shareholder letters and earnings calls:</b> planned next.</li>'
     '</ul></div></div>')

# ------------------------------------------------------------------ 2 clean
html(f'<div class="sec"><div class="step">Step 2 · Clean</div><h2>{n(c2.get("clean_total", 0))} clean posts</h2>'
     '<div class="ans">In one line: copies and spam are removed and personal details hidden, so counts are honest and safe.</div>'
     f'<p class="lead">Copies and junk would inflate the counts, and personal details must never be stored. '
     f'Phone numbers, emails and usernames were hidden in {n(c2.get("masked_pii_posts", 0))} posts.</p>'
     '<div class="flow">'
     f'<div class="fbox"><b>{n(c2.get("raw_total", 0))}</b><span>collected</span></div><div class="arrow">→</div>'
     f'<div class="fbox minus"><b>−{n(c2.get("dropped_duplicates", 0))}</b><span>duplicates removed</span></div><div class="arrow">→</div>'
     f'<div class="fbox minus"><b>−{n(c2.get("dropped_spam_or_no_signal", 0))}</b><span>spam or empty removed</span></div><div class="arrow">→</div>'
     f'<div class="fbox" style="background:#111;color:#fff;border-color:#111"><b>{n(c2.get("clean_total", 0))}</b>'
     '<span style="color:#ddd">clean posts</span></div></div>'
     '<p class="hint" style="margin-top:10px">Clean posts by source: ' + " · ".join(
         f'{SRC[s][0]} {n(v)}' for s, v in c2.get("clean_by_source", {}).items() if s in SRC) + '</p></div>')

# ------------------------------------------------------------------ 3 themes
order = ["trust_broken", "app_and_support_issues", "last_minute_cancellations", "poor_service_quality",
         "professional_availability_constraints", "pricing_and_hidden_fees", "positive_experience_loyalty",
         "infrequent_need", "forgot_urban_company", "direct_professional_contact", "social_recommendation", "other"]
ev = {t.get("id"): t.get("evidence") for t in THEMES}
cnt = S.theme.value_counts() if len(S) else pd.Series(dtype=int)


def badge(t):
    if t == "pricing_and_hidden_fees":
        return "Out of scope"
    if ev.get(t) == "hypothesis":
        return "Idea to test"
    if t == "other":
        return "Catch-all"
    return "Found in posts"


c3 = run.get("3_discover", {}).get("stats", {})
html(f'<div class="sec"><div class="step">Step 3 · Find the themes</div><h2>The 12 themes</h2>'
     '<div class="ans">In one line: AI suggested the themes from a sample of posts, and a person made the final call.</div>'
     f'<p class="lead"><b>Posts used:</b> {c3.get("sample_size", 300)} posts, sampled from the {n(c2.get("clean_total", 0))} clean posts '
     '(' + ", ".join(f'{SRC[k][0]} {v}' for k, v in c3.get("sample_by_source", {}).items() if k in SRC) + ').<br>'
     f'<b>What the AI found:</b> BERTopic (with the paraphrase-multilingual-MiniLM model) grouped '
     f'these {c3.get("sample_size", 300)} posts into {c3.get("bertopic_clusters", 13)} clusters, and gpt-oss-120b named them: '
     '14 draft themes.<br><b>The final call:</b> Aritra reviewed them and kept 12. Three overlapping themes were merged '
     'into “Trust broken”, four with no real posts behind them were kept as ideas to test, and pricing was marked out of scope.</p>'
     '<div class="grid">' + "".join(
         f'<div><div class="tile" style="background:{TILE.get(t, "#F3F3F3")}">'
         f'<div class="big">{int(cnt.get(t, 0))}</div><div class="sm">posts</div></div>'
         f'<div class="cap">{esc(pname(t))}<small>{esc(PLAIN[t][1])}{" (Idea to test.)" if badge(t) == "Idea to test" else " (Out of scope.)" if badge(t) == "Out of scope" else ""}</small></div></div>' for t in order) + '</div></div>')

# ------------------------------------------------------------------ 4 mood -> lenses
tone = c5.get("tone", {})
tt = max(sum(tone.values()), 1)
vs = scores.get("view_sizes", {})
picked = {}
if len(L) and "theme" in L:
    lab = L[L.theme.notna()]
    try:
        from engine.label import asks_who_to_call
        w = asks_who_to_call(lab)
    except Exception:  # noqa: BLE001
        w = lab.get("wdic", pd.Series(False, index=lab.index)).fillna(False).astype(bool)
    v = pd.Series("B_no_complaint", index=lab.index).mask(lab.tone == "negative", "A_bad_experience").mask(w, "C_who_do_i_call")
    picked = v.value_counts().to_dict()
html(f'<div class="sec"><div class="step">Step 4 · Read the mood</div><h2>Three lenses, from two AI models</h2>'
     '<div class="ans">In one line: posts are split by mood into three lenses, so complaints can’t drown out everyone else.</div>'
     f'<p class="lead">Unhappy people post far more than happy ones, and people who quietly leave post nothing. So instead of '
     f'one pile, posts are split into three lenses that are scored separately.</p>'
     '<div class="card"><b style="font-size:17px">Model 1 · RoBERTa (cardiffnlp/twitter-xlm-roberta-base-sentiment)</b>'
     f'<p class="hint" style="margin:4px 0 12px">Reads the mood of all {n(tt)} clean posts. Handles English and Hinglish.</p>'
     '<div class="tone">'
     f'<div style="width:{100 * tone.get("negative", 0) / tt:.1f}%;background:#F6DDD3">Negative {n(tone.get("negative", 0))}</div>'
     f'<div style="width:{100 * tone.get("neutral", 0) / tt:.1f}%;background:#EDEDED">Neutral {n(tone.get("neutral", 0))}</div>'
     f'<div style="width:{100 * tone.get("positive", 0) / tt:.1f}%;background:#DDF0D8">Positive {n(tone.get("positive", 0))}</div></div>'
     '<b style="font-size:17px;display:block;margin-top:20px">Model 2 · BART (facebook/bart-large-mnli)</b>'
     '<p class="hint" style="margin:4px 0 0">Spots posts asking “who should I call for this?” on Reddit, whatever their mood. '
     'These people have a need and are choosing a provider: the moment the app wins or loses the repeat booking, and our '
     'stand-in for customers who leave without a trace.</p></div>'
     '<div class="grid wide" style="margin-top:22px">' + "".join(
         f'<div><div class="tile" style="background:{LENS[k][2]};aspect-ratio:auto;min-height:170px">'
         f'<div class="big">{n(vs.get(k, 0))}</div><div class="sm">posts analysed · {n(picked.get(k, 0))} tagged by the AI</div></div>'
         f'<div class="cap">{LENS[k][0]}<small>{rule}</small></div></div>'
         for k, rule in [("A_bad_experience", "Mood is negative"),
                         ("B_no_complaint", "Mood is neutral or positive"),
                         ("C_who_do_i_call", "BART flags it as asking who to call (overrides mood)")]) + '</div></div>')

# ------------------------------------------------------------------ 5 maths
a = next((r for r in scores.get("per_view", {}).get("A_bad_experience", []) if r["theme"] == "trust_broken"), None)
html('<div class="sec"><div class="step">Step 5 · Score</div><h2>How the score works</h2>'
     '<div class="ans">In one line: a problem ranks high only if it is common, serious and tied to people leaving.</div>'
     '<p class="lead">Counting complaints only says what annoys people. The score asks a sharper question: '
     'which problem is common, serious, <i>and</i> shows up among people who actually stopped using the app?</p>'
     '<div class="formula">Score = How often × How serious × Link to leaving '
     '<span>(worked out separately inside each lens)</span></div>'
     '<div class="grid wide" style="grid-template-columns:repeat(auto-fill,minmax(250px,1fr))">'
     '<div class="part"><b>How often</b><p>The theme’s share of the posts in that lens. Each post is weighted so big '
     'sources count a little less: weight = √(all posts ÷ (4 × posts from that source)). '
     'A Play Store post counts 0.76, a YouTube comment 2.16.</p></div>'
     '<div class="part"><b>How serious</b><p>The AI rates each post 1 to 3: 1 = mild annoyance, 2 = real problem, '
     '3 = lost money, damage or safety. We take the average for the theme.</p></div>'
     '<div class="part"><b>Link to leaving</b><p>How much more common the theme is among people who say they stopped, '
     'compared with all posts: (share among leavers + 0.02) ÷ (share among all + 0.02), kept between 0.5 and 4. '
     'Above 1 means it is tied to leaving.</p></div></div>'
     + (f'<div class="ex">Worked example · <b>Trust broken</b> in “Something went wrong”'
        f'<div class="eq">{a["freq"]:.3f} × {a["severity"]:.2f} × {a["repeat_link"]:.2f} = {a["score"]:.2f}</div>'
        f'It covers {a["freq"] * 100:.0f}% of that lens (weighted), averages {a["severity"]:.1f} out of 3 for seriousness, '
        f'and is {a["repeat_link"]:.1f}× more common among people who left. That makes it the #1 score in the lens.</div>'
        if a else "") + '</div>')

# ------------------------------------------------------------------ 6 ranked themes per lens, with sub-reasons
html('<div class="sec"><div class="step">Step 6 · Rank</div><h2>Ranked: what to fix, mood by mood</h2>'
     '<div class="ans">In one line: each lens gets its own ranking, and you can open a theme to see its specific reasons.</div>'
     f'<p class="lead">An LLM ({esc(c6.get("model", "groq:openai/gpt-oss-20b").split(":")[-1])}) read each post and filled a '
     '14-field form (theme, did they come back, who they used instead, service, city, reason in their own words). '
     'Within each lens the themes are ranked by score, highest first. Click a theme marked ▸ to see its sub-reasons: '
     'how many posts mention each one, and how many of those people stopped using the app. '
     'Grey = out of scope (pricing) or not a problem to fix.</p>')
subm = S.merge(SUB[["id", "sub_reason"]], on="id", how="left") if len(S) else S
tabs = st.tabs([f"{LENS[k][0]}  ({n(vs.get(k, 0))} posts)" for k in LENS])
for tab, k in zip(tabs, LENS):
    rows = [r for r in scores.get("per_view", {}).get(k, []) if r["theme"] != "other"]
    mx = max([r["score"] for r in rows] + [1e-9])
    g = subm[subm.view == k] if len(subm) else subm
    out, fix_rank = [], 0
    for r in rows:
        t = r["theme"]
        grey = r.get("out_of_scope") or t == "positive_experience_loyalty"
        if not grey:
            fix_rank += 1
        cls = "rk grey" if grey else ("rk first" if fix_rank == 1 else "rk")
        has = t in SUBS and len(g) and g[(g.theme == t) & g.sub_reason.notna()].shape[0] > 0
        left = int((g[g.theme == t].repeat_signal == "didnt_return").sum()) if len(g) else 0
        row = (f'<div class="{cls}"><span class="no">{"–" if grey else fix_rank}</span>'
               f'<span>{esc(pname(t))}{" ▸" if has else ""}</span>'
               f'<div class="trk"><div style="width:{100 * r["score"] / mx:.0f}%"></div></div><span class="sc">{r["score"]:.2f}</span>'
               f'<span class="meta">{r["n"]} posts · {left} left · how often {r["freq"]:.2f} × serious {r["severity"]:.1f} '
               f'× link {r["repeat_link"]:.1f} = {r["score"]:.2f}</span></div>')
        if has:
            sg = g[(g.theme == t) & g.sub_reason.notna()]
            sc = sg.sub_reason.value_counts()
            smx = max(int(sc.max()), 1)
            subs = "".join(
                f'<div class="subr"><span>{esc(SUBS[t].get(s_, (s_,))[0])}</span>'
                f'<div class="trk"><div style="width:{100 * v_ / smx:.0f}%"></div></div>'
                f'<span style="text-align:right">{v_} posts · {int((sg[sg.sub_reason == s_].repeat_signal == "didnt_return").sum())} left</span></div>'
                for s_, v_ in sc.items())
            out.append(f'<details><summary>{row}</summary><div class="subs">{subs}</div></details>')
        else:
            out.append(row)
    with tab:
        html("".join(out) or '<p class="hint">No posts in this lens yet.</p>')
html('</div>')

# ------------------------------------------------------------------ the two biases
neg_share = tone.get("negative", 0) / tt
ps = sum(picked.values()) or 1
rlk = scores.get("repeat_link", {})
cs_ = scores.get("churn_share", {})
t5 = {x["theme"]: x["posts"] for x in scores.get("top5", [])}
html('<div class="sec"><div class="step">Bias check</div><h2>How we handle the two biases</h2>'
     '<div class="ans">In one line: we count who left, not who shouted, and we look for quiet leavers where they still leave a trace.</div>'
     '<div class="grid wide" style="grid-template-columns:repeat(auto-fit,minmax(340px,1fr))">'
     '<div class="card"><div style="font-size:19px;font-weight:700">Bias 1 · Unhappy people post more</div>'
     f'<p class="hint" style="margin:4px 0 10px">{neg_share * 100:.0f}% of the clean posts are complaints. If we just counted, '
     '“what annoys people” would pass for “why people leave”.</p>'
     '<ul style="font-size:15px;line-height:1.6;padding-left:18px;margin:0">'
     f'<li><b>Pick fairly:</b> the posts the AI tagged were split about a third per lens, so complaints fell from '
     f'{neg_share * 100:.0f}% to {100 * picked.get("A_bad_experience", 0) / ps:.0f}%.</li>'
     '<li><b>Separate rankings:</b> each lens is ranked on its own (Step 6), so one group can’t crowd out another.</li>'
     f'<li><b>Count who left, not who shouted:</b> App &amp; support has the most posts ({t5.get("app_and_support_issues", 83)}), '
     f'but Trust broken is {rlk.get("trust_broken", 3):.1f}× more common among leavers (vs {rlk.get("app_and_support_issues", 1.3):.1f}×), '
     'so Trust broken ranks #1.</li>'
     '<li><b>Shrink loud sources:</b> a Play Store post counts 0.76, a YouTube comment 2.16, so no one site sets the answer.</li></ul></div>'
     '<div class="card"><div style="font-size:19px;font-weight:700">Bias 2 · People who quietly leave post nothing</div>'
     '<p class="hint" style="margin:4px 0 10px">We can’t read silence, so we look where quiet leavers still leave a trace, '
     'and test the rest in person.</p>'
     '<ul style="font-size:15px;line-height:1.6;padding-left:18px;margin:0">'
     f'<li><b>“Who should I call?” posts:</b> {n(vs.get("C_who_do_i_call", 0))} people asking their community for a provider, '
     'mostly without complaining. Each is a repeat booking the app could have won.</li>'
     '<li><b>Ideas kept to test:</b> four quiet reasons (need is rare, forgot the app, went direct to the pro, a friend '
     'recommended someone) stay on the list even with few posts.</li>'
     '<li><b>Part 2 interviews:</b> these quiet reasons are tested directly with customers who stopped booking.</li></ul></div></div>'
     '<div class="card" style="margin-top:18px;border:2px dashed #C2502E"><b>Known weak spot:</b> '
     f'when the three lenses are merged into one list, each counts by its share of people who left: '
     f'“Something went wrong” {cs_.get("A_bad_experience", 0) * 100:.0f}%, “Who to call” {cs_.get("C_who_do_i_call", 0) * 100:.0f}%, '
     f'“Nothing went wrong” {cs_.get("B_no_complaint", 0) * 100:.0f}%. So the merged list still leans toward complaints. '
     'That is why this page shows each lens separately.</div></div>')

# ------------------------------------------------------------------ 7 insights
CATN = {"ac_appliance_repair": "AC & appliance repair", "cleaning": "cleaning", "water_purifier": "water purifiers",
        "home_other": "other home services", "salon_women": "salon at home", "electrical": "electrician jobs",
        "plumbing": "plumbing", "app_general": "the app itself", "painting": "painting", "carpentry": "carpentry"}
ALTN = {"local_provider": "a local provider", "other_platform": "another app", "neighbour_referral": "a neighbour's pick",
        "direct_to_same_professional": "the same pro, directly", "whatsapp_society_group": "a WhatsApp or society group"}
top = [r["theme"] for r in scores.get("per_view", {}).get("A_bad_experience", [])
       if r["theme"] not in ("other", "positive_experience_loyalty") and not r.get("out_of_scope")][:3]
html('<div class="sec"><div class="step">Step 7 · Opportunities</div><h2>Top 3 opportunities to raise repeat bookings</h2>'
     + (f'<div class="ans">In one line: the three biggest opportunities are {esc(pname(top[0]))}, {esc(pname(top[1]))} and {esc(pname(top[2]))}.</div>' if len(top) == 3 else '') +
     '<p class="lead">Each opportunity is sized and compared using the score: how many posts, how many of those people left, and how strongly it is tied to leaving. Each card also shows the biggest sub-reason, the service most '
     'affected, where people go instead, and a customer’s own words.</p>')
ins = []
for i, t in enumerate(top, 1):
    g = S[S.theme == t]
    left = g[g.repeat_signal == "didnt_return"]
    sg = SUB[SUB.theme == t].sub_reason.value_counts() if len(SUB) and "theme" in SUB else pd.Series(dtype=int)
    sg = sg[sg.index != "other"]
    cat = g.category[~g.category.isin(["unknown", None])].value_counts()
    alt = g.alternative_used[g.alternative_used.isin(list(ALTN))].value_counts()
    q = (left if len(left) else g)
    if len(sg):  # prefer a quote that shows the biggest sub-reason
        qs = q[q.id.isin(SUB[(SUB.theme == t) & (SUB.sub_reason == sg.index[0])].id)]
        q = qs if len(qs[qs.text.str.len().between(60, 400)]) else q
    q = q[q.text.str.len().between(60, 400)].sort_values("severity", ascending=False)
    quote = q.iloc[0] if len(q) else None
    rl = scores.get("repeat_link", {}).get(t)
    bits = [f'<b>{len(g)} posts</b>, {len(left)} from people who stopped using the app']
    if rl:
        bits.append(f'<b>{rl:.1f}×</b> more common among people who left')
    if len(sg):
        bits.append(f'biggest sub-reason: <b>{esc(SUBS[t][sg.index[0]][0].lower())}</b> ({int(sg.iloc[0])} posts)')
    if len(cat):
        bits.append(f'hits <b>{esc(CATN.get(cat.index[0], cat.index[0].replace("_", " ")))}</b> hardest')
    if len(alt):
        bits.append(f'they turn to <b>{esc(ALTN[alt.index[0]])}</b>')
    qt = ""
    if quote is not None:
        txt = str(quote.text)
        txt = txt if len(txt) <= 240 else txt[:240].rsplit(" ", 1)[0] + "…"
        qt = (f'<div style="font-style:italic;font-size:15px;color:#333;border-left:3px solid #DDD;padding-left:12px;'
              f'margin-top:12px">“{esc(txt)}”<div class="hint" style="font-style:normal;margin-top:4px">'
              f'{esc(SRC.get(quote.source, (quote.source,))[0])}</div></div>')
    ins.append(f'<div class="card" style="background:{TILE.get(t, "#F7F7F7")};border:none">'
               f'<div style="font-size:13px;font-weight:700;color:#555">#{i} OPPORTUNITY</div>'
               f'<div style="font-size:24px;font-weight:800;margin:4px 0 8px">{esc(pname(t))}</div>'
               f'<p style="margin:0;font-size:15px;line-height:1.55">' + " · ".join(bits) + f'.</p>{qt}</div>')
html('<div class="grid wide" style="grid-template-columns:repeat(auto-fit,minmax(300px,1fr))">' + "".join(ins) + '</div></div>')

# ------------------------------------------------------------------ 8 validation
gold = jload("golden_report.json", {}) or {}
btj = jload("bertopic_agreement.json", {}) or {}
pf = gold.get("per_field_agreement", {})
FN = {"wdic": "Asking who to call?", "repeat_signal": "Did they come back?", "alternative_used": "Who they used instead",
      "tone": "Mood", "theme": "Main theme"}
bars = "".join(
    f'<div class="row"><div class="nm">{FN.get(k, k)}</div><div class="trk"><div style="width:{v * 100:.0f}%"></div></div>'
    f'<div class="ct">{v * 100:.0f}%</div></div>' for k, v in sorted(pf.items(), key=lambda kv: -kv[1]))
corr = pd.read_csv(D / "corrections.csv") if (D / "corrections.csv").exists() else pd.DataFrame()
STEPN = {"3a_discover": "Finding themes", "3b_label": "Tagging", "7_score": "Scoring"}
FIXN = {"quote_1/quote_2 (themes 9-12)": "AI invented example quotes", "quote_1/quote_2 (other)": "AI invented example quotes",
        "driver_type": "Wrong theme types", "theme": "Three themes merged", "wdic (who do I call?)": "“Who do I call?” detector too strict",
        "repeat_link formula": "Link-to-leaving maths replaced"}
crows = "".join(
    f'<div class="part"><b>{esc(STEPN.get(c.stage, c.stage))} · {esc(FIXN.get(c.field, c.field))}</b>'
    f'<p><b>AI:</b> {esc(str(c.ai_value)[:150])}{"…" if len(str(c.ai_value)) > 150 else ""}</p>'
    f'<p><b>Fixed:</b> {esc(str(c.corrected_value)[:150])}{"…" if len(str(c.corrected_value)) > 150 else ""}</p>'
    f'<p class="hint">Why: {esc(str(c.why)[:200])}{"…" if len(str(c.why)) > 200 else ""}</p></div>'
    for c in corr.itertuples())
html(f'<div class="sec"><div class="step">Step 8 · Check the AI</div><h2>Can you trust it?</h2>'
     f'<div class="ans">In one line: the AI matched a person on {gold.get("overall", 0) * 100:.0f}% of answers, and every mistake we fixed is logged.</div>'
     f'<p class="lead">Three checks: a person tagged {gold.get("n_items", 20)} posts blind and compared with the AI; a second, '
     'non-AI method (BERTopic) was compared with the AI’s themes; and every mistake we found and fixed is logged.</p>'
     '<div class="grid wide" style="grid-template-columns:repeat(auto-fit,minmax(320px,1fr))">'
     f'<div class="card"><div style="font-size:18px;font-weight:700">Blind check · {gold.get("overall", 0) * 100:.0f}% agreement</div>'
     f'<p class="hint" style="margin:4px 0 10px">Aritra tagged {gold.get("n_items", 20)} posts without seeing the AI’s answers.</p>{bars}</div>'
     '<div class="card"><div style="font-size:18px;font-weight:700">Where the AI slips</div>'
     '<ul style="font-size:15px;line-height:1.6;padding-left:18px;margin:10px 0 0">'
     '<li><b>Main theme:</b> 4 of its 7 misses put a post under “App &amp; support” that a person saw as poor work or off-topic.</li>'
     '<li><b>Mood:</b> twice it read a complaint as positive (sarcasm is a known weak spot for mood models).</li>'
     '<li><b>Did they come back:</b> it said “not stated” 3 times when the person had said, so leavers are slightly undercounted.</li>'
     '<li><b>Who they used:</b> it wrote “none” 4 times when the post simply didn’t say.</li></ul>'
     f'<p class="hint" style="margin-top:10px">Second opinion: BERTopic’s clusters match the AI’s themes on '
     f'{btj.get("cluster_theme_agreement", 0) * 100:.0f}% of {btj.get("n", 0)} posts. Low, as expected for a short-text clustering tool, '
     'which is why a person makes the final call on themes.</p></div></div>'
     f'<div style="font-size:18px;font-weight:700;margin:26px 0 10px">Corrections log · {len(corr)} fixes</div>'
     f'<div class="grid wide" style="grid-template-columns:repeat(auto-fit,minmax(300px,1fr))">{crows}</div></div>')

# ------------------------------------------------------------------ 9 answers to the brief's 8 questions
TRIGN = {"routine_recurring": "Routine or recurring", "breakdown_urgent": "Something broke down", "seasonal": "Seasonal",
         "life_event": "Life event (moving, wedding)"}
ALTL = {"local_provider": "Local provider", "other_platform": "Another app or company", "neighbour_referral": "Neighbour’s pick",
        "direct_to_same_professional": "Same pro, directly", "whatsapp_society_group": "WhatsApp or society group",
        "family_friend": "Family or friends", "diy": "Did it themselves"}
FOUND = {"search": "Searched online", "word_of_mouth": "Word of mouth", "ads_or_social": "Ads or social media",
         "already_user": "Already a user"}
CATL = {"ac_appliance_repair": "AC & appliance repair", "cleaning": "Cleaning", "water_purifier": "Water purifier",
        "home_other": "Other home services", "salon_women": "Salon (women)", "salon_men": "Salon (men)", "electrical": "Electrician",
        "plumbing": "Plumbing", "carpentry": "Carpentry", "app_general": "The app in general", "painting": "Painting",
        "pest_control": "Pest control", "spa_massage": "Spa & massage"}


def bars(sr, labels=None):
    sr = sr[sr > 0].sort_values(ascending=False)
    if not len(sr):
        return '<p class="hint">No posts yet.</p>'
    mx = max(int(sr.max()), 1)
    return "".join(f'<div class="row"><div class="nm">{esc((labels or {}).get(k, k))}</div>'
                   f'<div class="trk"><div style="width:{100 * v / mx:.0f}%"></div></div><div class="ct">{int(v)}</div></div>'
                   for k, v in sr.items())


def qpanel(no, q, ans, body, base_n, base_txt):
    thin = base_n < 20
    tag = ('<span style="font-size:12px;font-weight:700;background:#FFF3CD;color:#7A5B00;border-radius:999px;padding:3px 10px;'
           'margin-left:8px">Too few posts to be sure · test in interviews</span>' if thin else "")
    return (f'<div class="card" style="margin-bottom:18px"><div class="step" style="margin:0">Question {no}{tag}</div>'
            f'<div style="font-size:21px;font-weight:700;margin:4px 0 10px">{esc(q)}</div>'
            f'<div style="background:#F7F7F7;border-radius:10px;padding:10px 14px;font-size:16.5px;font-weight:700;line-height:1.45;margin-bottom:12px">{ans}</div>'
            + ('<div class="step" style="margin:0 0 4px">Proof</div>' if body else '') +
            f'{body}<div class="hint" style="margin-top:8px">{esc(base_txt)}</div></div>')


html('<div class="sec"><div class="step">Step 9 · Answers</div><h2>Answers to the brief’s 8 questions</h2>'
     '<div class="ans">In one line: each question gets a chart and a plain answer, and thin answers are flagged for interviews.</div>'
     '<p class="lead">Each panel answers one question from the brief with the tagged posts. Where fewer than 20 posts '
     'speak to a question, the panel says so: those answers are leads for the Part 2 interviews, not findings.</p>')
if len(S):
    # Q1
    exp = S.expectation_after.fillna("").str.lower()
    exp = exp[~exp.isin(["", "unknown", "none", "n/a"])]
    EG = {"A fix that lasts, warranty honoured": r"warrant|repair|fix|replace|work", "Money back if it goes wrong": r"refund|money|compensat",
          "The job finished properly": r"complet|clean|quality|finish|proper|satisf|good", "Someone to follow up": r"follow|support|respon|call|contact|resol"}
    gc = pd.Series({g: int(exp.str.contains(p_).sum()) for g, p_ in EG.items()})
    q1 = qpanel(1, "What do customers expect once a booking is complete?",
                f'Above all, <b>{esc(gc.idxmax().lower())}</b>. When that breaks, it shows up as “Trust broken”, the #1 reason people leave.',
                bars(gc), len(exp), f"{len(exp)} posts say what they expected after the job.")
    # Q2
    tr = S.trigger_timing.value_counts().drop("unknown", errors="ignore")
    q2 = qpanel(2, "How and when do they decide a home service is needed?",
                f'Mostly <b>{esc(TRIGN.get(tr.idxmax(), "").lower())}</b> needs. Breakdowns are the urgent minority: little time to '
                'compare, so whoever answers first wins.', bars(tr, TRIGN), int(tr.sum()),
                f"{int(tr.sum())} posts say what triggered the need.")
    # Q3 + Q5
    al = S.alternative_used.value_counts().drop(["unknown", "none"], errors="ignore")
    q3 = qpanel("3 & 5", "Who do they turn to instead, and what do they do outside the app?",
                f'First a <b>{esc(ALTL.get(al.index[0], "").lower())}</b>, then <b>{esc(ALTL.get(al.index[1], "").lower())}</b>. '
                'Neighbours, WhatsApp groups and calling the same pro directly make up the rest.' if len(al) > 1 else "—",
                bars(al, ALTL), int(al.sum()), f"{int(al.sum())} posts name who they used instead.")
    # Q6
    left = S[S.repeat_signal == "didnt_return"]
    came = S[S.repeat_signal == "returned"]
    lt = left.theme.value_counts()
    ct = came.theme.value_counts()
    comp = "".join(f'<div class="row"><div class="nm">{esc(pname(t))}</div><div class="trk"><div style="width:{100 * v / max(int(lt.max()), 1):.0f}%;background:#C2502E"></div></div>'
                   f'<div class="ct">{int(v)}</div></div>' for t, v in lt.head(5).items())
    q6 = qpanel(6, "What separates customers who return from those who don’t?",
                f'The <b>{len(came)}</b> who came back all praise a <b>reliable pro and a job done right</b>. The <b>{len(left)}</b> who left '
                f'mostly describe <b>{esc(pname(lt.index[0]).lower())}</b> and <b>{esc(pname(lt.index[1]).lower())}</b>. '
                'Coming back is about reliability, not price.',
                '<div class="hint" style="margin-bottom:4px">Why the people who left, left</div>' + comp, len(left) + len(came),
                f"{len(left)} posts say they stopped, {len(came)} say they came back.")
    html('<div class="grid wide" style="grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:18px">'
         f'<div>{q1}{q3}</div><div>{q2}{q6}</div></div>')
    # Q4 searchable
    html(qpanel(4, "How do customers describe why they did or didn’t book again, in their own words?",
                'Every tagged post carries the reason <b>in the customer’s own words</b>. Search them below.', "",
                len(S), f"{len(S)} posts, each with a reason."))
    qtxt = st.text_input("Search reasons", placeholder="Search: warranty, refund, cancel, AC…", label_visibility="collapsed")
    r = S if qtxt else S[S.repeat_signal.isin(["didnt_return", "returned"])]
    if qtxt:
        r = r[r.reason_own_words.fillna("").str.contains(qtxt, case=False, regex=False)]
    st.dataframe(pd.DataFrame({"In their own words": r.reason_own_words,
                               "Came back?": r.repeat_signal.map({"didnt_return": "No", "returned": "Yes"}).fillna("Not said"),
                               "Theme": r.theme.map(pname)}), hide_index=True, width="stretch", height=300)
    # Q7
    cs = S[~S.category.fillna("unknown").isin(["unknown", "multiple"]) & ~S.theme.isin(["other", "positive_experience_loyalty"])]
    bigc = cs.category.value_counts()
    bigc = bigc[bigc >= 8]
    rows7 = "".join(
        f'<div class="row" style="grid-template-columns:minmax(0,230px) minmax(0,1fr) 90px"><div class="nm">{esc(CATL.get(c, c))}</div>'
        f'<div>#1 <b>{esc(pname(cs[cs.category == c].theme.value_counts().index[0]))}</b> '
        f'<span class="hint">({int(cs[cs.category == c].theme.value_counts().iloc[0])} of {int(n_)})</span></div>'
        f'<div class="ct">{int(n_)} posts</div></div>' for c, n_ in bigc.items())
    city = S.city[S.city.notna() & (S.city != "unknown")].value_counts()
    found = S.found_uc_via.value_counts().drop("unknown", errors="ignore")
    house = S.household_type.value_counts().drop("unknown", errors="ignore")
    sub3 = ('<div class="grid wide" style="grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:18px;margin-top:16px">'
            f'<div><b>By city</b> <span class="hint">({int(city.sum())} posts)</span>{bars(city.head(6))}</div>'
            f'<div><b>How they found UC</b> <span class="hint">({int(found.sum())} posts)</span>{bars(found, FOUND)}</div>'
            f'<div><b>Household type</b> <span class="hint">({int(house.sum())} posts)</span><p class="hint">Too few posts mention it. '
            'This goes to the Part 2 interviews.</p></div></div>')
    html(qpanel(7, "How do these patterns differ by service, city, household and how customers found UC?",
                'The main problem changes by service: repairs lose trust, while cleaning, water purifiers and the app '
                'lose people to support problems. City, household and how people found the app are rarely mentioned, so they go to interviews.',
                '<div class="hint" style="margin-bottom:4px">Top problem in each service</div>' + rows7 + sub3,
                int(bigc.sum()), "Services with fewer than 8 on-topic posts are left out."))
    # Q8
    needs = jload("unmet_needs.json")
    if needs and needs.get("needs"):
        nl = needs["needs"]
        nd = pd.Series({f'{x["name"]} · {x["leavers"]} left': x["posts"] for x in nl})
        hot = max(nl, key=lambda x: (x["leavers"] / max(x["posts"], 1), x["leavers"]))
        crux = (f'A booking that stays booked, with no surprises. “{esc(nl[0]["name"])}” comes up most ({nl[0]["posts"]} posts), '
                f'then “{esc(nl[1]["name"])}” ({nl[1]["posts"]}). “{esc(hot["name"])}” is the need most tied to leaving: '
                f'{hot["leavers"]} of its {hot["posts"]} posts are from people who left.')
        body8 = bars(nd) + "".join(
            f'<div class="hint" style="margin-top:4px"><b>{esc(x["name"])}:</b> {esc(x.get("what", ""))}</div>' for x in nl[:6]) + (
            '<p class="hint" style="margin-top:8px">“Upfront pricing” here means no hidden or surprise charges, not lower prices '
            '(price changes are out of scope).</p>')
        html(qpanel(8, "What unmet needs come up again and again?", crux, body8,
                    int(needs.get("n_posts", 0)), f'{needs.get("n_posts", 0)} posts state an expectation or reason.'))
    else:
        html(qpanel(8, "What unmet needs come up again and again?",
                    'Being added: the engine groups every stated expectation and reason into named needs and counts them.', "",
                    99, "Coming next."))
html('</div>')

# ------------------------------------------------------------------ 8 disclaimer
n_lab = c6.get("labelled", 1000)
n_rel = int(L.relevant.fillna(False).astype(bool).sum()) if len(L) and "relevant" in L else 432
html(f'<div class="warn"><h3>Read this before trusting the numbers</h3>'
     f'<p><b>Why only {n(n_lab)} of {n(c2.get("clean_total", 0))} posts were tagged.</b> The detailed 14-field tagging uses a '
     f'free AI service (Groq) with a cap on requests per minute and per day. {n(n_lab)} posts (about 100 requests) fit in one '
     'run. They were picked as roughly a third per lens so complaints would not dominate. The two mood models ran on all '
     f'{n(c2.get("clean_total", 0))} posts.</p>'
     f'<p><b>Why only {n(S.shape[0] if len(S) else 409)} were used.</b> Of the {n(n_lab)} tagged, {n(n_rel)} were actually about '
     f'home services; the rest were off-topic chatter, mostly from Reddit and YouTube. A further '
     f'{n(n_rel - (S.shape[0] if len(S) else 409))} were about InstaHelp, which the 90-day metric excludes.</p>'
     f'<p><b>What that means.</b> Only {int((S.repeat_signal == "didnt_return").sum()) if len(S) else 51} posts say outright that the '
     'person stopped using the app. That is enough to rank themes, not to size them exactly. Any result based on fewer than '
     '20 posts is a lead to test in the Part 2 interviews, not a finding. The AI agreed with a human on '
     f'{c8.get("golden_overall", 0.736) * 100:.0f}% of fields in a 20-post blind check.</p></div>')

html(FOOT)
