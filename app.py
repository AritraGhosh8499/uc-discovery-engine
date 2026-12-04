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
try:
    from engine.score import TRUST_SPLIT
except Exception:  # noqa: BLE001
    TRUST_SPLIT = {}
if len(SUB) and "theme" in SUB and "trust_broken" in SUBS:
    _m = SUB.theme == "trust_broken"
    SUB.loc[_m, "theme"] = SUB.loc[_m, "sub_reason"].map(TRUST_SPLIT).fillna("other")
    SUBS = dict(SUBS, damage_or_theft={k: v for k, v in SUBS["trust_broken"].items()
                                       if k in ("damaged_property", "theft_safety_harassment")})

c1 = run.get("1_collect", {}).get("stats", {})
c2 = run.get("2_clean", {}).get("stats", {})
c5 = run.get("5_tone_wdic", {}).get("stats", {})
c6 = run.get("6_label", {}).get("stats", {})
c8 = run.get("8_validate", {}).get("stats", {})

PLAIN = {
    "trust_broken": ("Trust broken", "Overcharged by deception, a failed repair with the warranty refused, or belongings damaged or stolen."),
    "upsold_or_misdiagnosed": ("Upsold or misdiagnosed", "Unneeded parts, a wrong diagnosis or an inflated quote at the door."),
    "damage_or_theft": ("Damage or theft", "Belongings damaged or stolen during the job, and no one takes responsibility."),
    "warranty_refused": ("Warranty refused", "The repair fails and the warranty or a free redo is refused."),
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
    "trust_broken": "#F6DDD3", "upsold_or_misdiagnosed": "#F6DDD3", "damage_or_theft": "#F3D5CC", "warranty_refused": "#F8E4DC", "app_and_support_issues": "#DCE7F3", "last_minute_cancellations": "#F4E6C8",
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
     '<p class="lead" style="margin-bottom:10px">Every step with its numbers: sources, cleaning, the 14 themes, the scoring maths, '
     'rankings with sub-reasons, the bias checks, the AI accuracy check, and answers to all 8 questions.</p></div>')
_c1, _c2 = st.columns([1, 3])
with _c1:
    if st.button("Hide details ↑" if st.session_state.get("explore") else "Explore in detail ↓", type="primary", width="stretch"):
        st.session_state["explore"] = not st.session_state.get("explore", False)
        st.rerun()
if not st.session_state.get("explore"):
    html(FOOT)
    st.stop()

# ------------------------------------------------------------------ explore in detail: data for the click-through slides
X: dict = {}
by = c1.get("by_source", {})
where = c1.get("by_where", {})
n_sub = len({k.lower() for k in where.get("reddit", {})})
n_vid = len(where.get("youtube", {}))
detail = {"play_store": "Newest + most relevant reviews", "app_store": "Most recent + most helpful reviews",
          "reddit": f"{n_sub} city and India communities", "youtube": f"Comments on {n_vid} home-service videos"}
X["collect"] = {"total": int(c2.get("raw_total", sum(by.values()))),
                "src": [{"name": SRC[s][0], "what": detail[s], "n": int(by.get(s, 0)), "bg": SRC[s][2]}
                        for s in ["play_store", "app_store", "reddit", "youtube"]]}
X["clean"] = {"raw": int(c2.get("raw_total", 0)), "dup": int(c2.get("dropped_duplicates", 0)),
              "spam": int(c2.get("dropped_spam_or_no_signal", 0)), "pii": int(c2.get("masked_pii_posts", 0)),
              "clean": int(c2.get("clean_total", 0)), "inf": int(c2.get("for_labelling", 0)),
              "low": int(c2.get("low_info", 0)),
              "by": [[SRC[s][0], int(v), SRC[s][2]] for s, v in c2.get("clean_by_source", {}).items() if s in SRC]}

order = ["upsold_or_misdiagnosed", "damage_or_theft", "warranty_refused", "app_and_support_issues", "last_minute_cancellations", "poor_service_quality",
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
cl = []
for k, v in (c3.get("cluster_names") or {}).items():
    nm, _, num = str(v).rpartition(" (")
    cl.append([nm.strip() or "Unnamed group", int(num.rstrip(")") or 0) if num.rstrip(")").isdigit() else 0])
X["themes"] = {"sample": int(c3.get("sample_size", 300)), "clusters": int(c3.get("bertopic_clusters", 13)),
               "unclustered": int(c3.get("unclustered", 0)), "cl": cl, "drafts": c3.get("draft_themes", []),
               "tiles": [{"name": pname(t), "what": PLAIN[t][1], "n": int(cnt.get(t, 0)), "bg": TILE.get(t, "#F3F3F3"),
                          "badge": badge(t)} for t in order]}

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
    picked = {k: int(x) for k, x in v.value_counts().to_dict().items()}
X["mood"] = {"total": int(tt), "neg": int(tone.get("negative", 0)), "neu": int(tone.get("neutral", 0)),
             "pos": int(tone.get("positive", 0)),
             "lenses": [{"name": LENS[k][0], "rule": r_, "n": int(vs.get(k, 0)), "tagged": int(picked.get(k, 0)), "bg": LENS[k][2]}
                        for k, r_ in [("A_bad_experience", "Mood is negative"), ("B_no_complaint", "Mood is neutral or positive"),
                                      ("C_who_do_i_call", "BART says they are asking who to call")]]}

_A = [r for r in scores.get("per_view", {}).get("A_bad_experience", [])
      if r["theme"] not in ("other", "positive_experience_loyalty") and not r.get("out_of_scope")]
a = _A[0] if _A else None
X["score"] = ({"name": pname(a["theme"]), "freq": round(a["freq"], 3), "sev": round(a["severity"], 2),
               "link": round(a["repeat_link"], 2), "score": round(a["score"], 2)} if a else None)

subm = S.merge(SUB[["id", "sub_reason"]], on="id", how="left") if len(S) else S
X["rank"] = []
for k in LENS:
    rows = [r for r in scores.get("per_view", {}).get(k, []) if r["theme"] != "other"]
    mx = max([r["score"] for r in rows] + [1e-9])
    g = subm[subm.view == k] if len(subm) else subm
    out, fix_rank = [], 0
    for r in rows:
        t = r["theme"]
        grey = bool(r.get("out_of_scope") or t == "positive_experience_loyalty")
        if not grey:
            fix_rank += 1
        subs = []
        if t in SUBS and len(g):
            sg = g[(g.theme == t) & g.sub_reason.notna()]
            for s_, v_ in sg.sub_reason.value_counts().items():
                subs.append([SUBS[t].get(s_, (s_,))[0], int(v_), int((sg[sg.sub_reason == s_].repeat_signal == "didnt_return").sum())])
        out.append({"name": pname(t), "no": "–" if grey else fix_rank, "grey": grey, "score": round(r["score"], 2),
                    "pct": round(100 * r["score"] / mx), "n": int(r["n"]),
                    "left": int((g[g.theme == t].repeat_signal == "didnt_return").sum()) if len(g) else 0,
                    "freq": round(r["freq"], 2), "sev": round(r["severity"], 1), "link": round(r["repeat_link"], 1), "subs": subs})
    X["rank"].append({"name": LENS[k][0], "n": int(vs.get(k, 0)), "bg": LENS[k][2], "rows": out})

ps = sum(picked.values()) or 1
rlk = scores.get("repeat_link", {})
cs_ = scores.get("churn_share", {})
t5 = {x["theme"]: x["posts"] for x in scores.get("top5", [])}
X["bias"] = {"neg": round(100 * tone.get("negative", 0) / tt), "negA": round(100 * picked.get("A_bad_experience", 0) / ps),
             # loudest theme vs #1 theme inside "something went wrong"
             "loud": pname(max(_A, key=lambda r: r["n"])["theme"]) if _A else "", "loud_n": int(max(_A, key=lambda r: r["n"])["n"]) if _A else 0,
             "loud_rl": round(max(_A, key=lambda r: r["n"])["repeat_link"], 1) if _A else 0,
             "top": pname(_A[0]["theme"]) if _A else "", "top_n": int(_A[0]["n"]) if _A else 0,
             "top_rl": round(_A[0]["repeat_link"], 1) if _A else 0,
             "up_rl": round(rlk.get("upsold_or_misdiagnosed", 0), 1), "dm_rl": round(rlk.get("damage_or_theft", 0), 1),
             "up_n": int(cnt.get("upsold_or_misdiagnosed", 0)), "dm_n": int(cnt.get("damage_or_theft", 0)),
             "lensC": int(vs.get("C_who_do_i_call", 0)),
             # worked example in plain counts: share of all posts vs share of posts from people who left
             "N": int(len(S)), "L": int((S.repeat_signal == "didnt_return").sum()) if len(S) else 0,
             "ex": [[pname(r["theme"]), int((S.theme == r["theme"]).sum()),
                     int(((S.theme == r["theme"]) & (S.repeat_signal == "didnt_return")).sum()), round(r["repeat_link"], 1)]
                    for r in ([_A[0], max(_A, key=lambda r: r["n"])] if _A and len(S) else [])],
             "churn": [[LENS[k][0], round(100 * cs_.get(k, 0)), LENS[k][2]] for k in LENS]}


# Step-by-step numbers for the two "how each bias was handled" pages (same data and formulas as engine/score.py).
def _bias_detail():
    if not len(S) or not _A or "w" not in S:
        return {}
    left = S[S.repeat_signal == "didnt_return"]
    A_ = S[S.view == "A_bad_experience"]

    def step(r):
        t = r["theme"]
        pa = S.loc[S.theme == t, "w"].sum() / S.w.sum()
        pl = left.loc[left.theme == t, "w"].sum() / max(left.w.sum(), 1e-9)
        return {"name": pname(t), "n_a": int(r["n"]), "pa": round(100 * pa, 1), "pl": round(100 * pl, 1),
                "freq": round(r["freq"], 2), "sev": round(r["severity"], 2), "link": round(r["repeat_link"], 2),
                "score": round(r["score"], 2), "sev3": int(((A_.theme == t) & (A_.severity == 3)).sum()),
                "sev2": int(((A_.theme == t) & (A_.severity == 2)).sum()), "sev1": int(((A_.theme == t) & (A_.severity == 1)).sum()),
                "n_all": int((S.theme == t).sum()), "n_left": int((left.theme == t).sum()),
                "wsum": round(float(A_.loc[A_.theme == t, "w"].sum()), 1), "Awsum": round(float(A_.w.sum()), 1)}
    rd = S[S.source == "reddit"]
    C_ = S[S.view == "C_who_do_i_call"]
    alt = C_.alternative_used[~C_.alternative_used.isin(["none", "unknown"]) & C_.alternative_used.notna()]
    w_ = S.groupby("source").agg(n=("id", "size"), w=("w", "first")).sort_values("n", ascending=False)
    return {"N": int(len(S)), "L": int(len(left)), "R": int((S.repeat_signal == "returned").sum()),
            "nA": int(len(A_)), "top": step(_A[0]), "loud": step(max(_A, key=lambda r: r["n"])),
            "w": [[str(k), int(v.n), round(float(v.w), 2)] for k, v in w_.iterrows()],
            "reddit": int(len(rd)), "search": int((rd.kind == "who_do_i_call").sum()),
            "bart": int(rd.wdic.fillna(False).astype(bool).sum()), "C": int(len(C_)),
            "c_uc": int((C_.kind == "uc_mention").sum()), "alt_n": int(len(alt)),
            "alt": [[ALTN.get(k, k), int(v)] for k, v in alt.value_counts().items()]}


CATN = {"ac_appliance_repair": "AC & appliance repair", "cleaning": "cleaning", "water_purifier": "water purifiers",
        "home_other": "other home services", "salon_women": "salon at home", "electrical": "electrician jobs",
        "plumbing": "plumbing", "app_general": "the app itself", "painting": "painting", "carpentry": "carpentry"}
ALTN = {"local_provider": "a local provider", "other_platform": "another app", "neighbour_referral": "a neighbour's pick",
        "direct_to_same_professional": "the same pro, directly", "whatsapp_society_group": "a WhatsApp or society group"}
X["biasd"] = _bias_detail()
top = [r["theme"] for r in scores.get("per_view", {}).get("A_bad_experience", [])
       if r["theme"] not in ("other", "positive_experience_loyalty") and not r.get("out_of_scope")][:3]
X["opps"] = []
for t in top:
    g = S[S.theme == t]
    left = g[g.repeat_signal == "didnt_return"]
    sg = SUB[SUB.theme == t].sub_reason.value_counts() if len(SUB) and "theme" in SUB else pd.Series(dtype=int)
    sg = sg[sg.index != "other"]
    cat = g.category[~g.category.isin(["unknown", None])].value_counts()
    alt = g.alternative_used[g.alternative_used.isin(list(ALTN))].value_counts()
    q = (left if len(left) else g)
    if len(sg):
        qs = q[q.id.isin(SUB[(SUB.theme == t) & (SUB.sub_reason == sg.index[0])].id)]
        q = qs if len(qs[qs.text.str.len().between(60, 400)]) else q
    q = q[q.text.str.len().between(60, 400)].sort_values("severity", ascending=False)
    txt = str(q.iloc[0].text) if len(q) else ""
    X["opps"].append({"name": pname(t), "bg": TILE.get(t, "#F7F7F7"), "posts": len(g), "left": len(left),
                      "rl": round(rlk.get(t, 0) or 0, 1),
                      "sub": SUBS[t][sg.index[0]][0] if len(sg) else "", "subn": int(sg.iloc[0]) if len(sg) else 0,
                      "cat": CATN.get(cat.index[0], cat.index[0].replace("_", " ")) if len(cat) else "",
                      "alt": ALTN[alt.index[0]] if len(alt) else "",
                      "quote": txt if len(txt) <= 240 else txt[:240].rsplit(" ", 1)[0] + "…",
                      "src": SRC.get(q.iloc[0].source, (q.iloc[0].source,))[0] if len(q) else ""})

gold = jload("golden_report.json", {}) or {}
btj = jload("bertopic_agreement.json", {}) or {}
FN = {"wdic": "Asking who to call?", "repeat_signal": "Did they come back?", "alternative_used": "Who they used instead",
      "tone": "Mood", "theme": "Main theme"}
corr = pd.read_csv(D / "corrections.csv") if (D / "corrections.csv").exists() else pd.DataFrame()
STEPN = {"3a_discover": "Finding themes", "3b_label": "Tagging", "7_score": "Scoring"}
FIXN = {"theme (Trust broken)": "“Trust broken” split into what happened", "quote_1/quote_2 (themes 9-12)": "AI invented example quotes", "quote_1/quote_2 (other)": "AI invented example quotes",
        "driver_type": "Wrong theme types", "theme": "Three themes merged", "wdic (who do I call?)": "“Who do I call?” detector too strict",
        "repeat_link formula": "Link-to-leaving maths replaced"}


def cut(s, k):
    s = str(s)
    return s if len(s) <= k else s[:k].rsplit(" ", 1)[0] + "…"


X["trust"] = {"overall": round(100 * gold.get("overall", 0)), "n": int(gold.get("n_items", 20)),
              "fields": [[FN.get(k, k), round(100 * v)] for k, v in sorted(gold.get("per_field_agreement", {}).items(), key=lambda kv: -kv[1])],
              "bt": round(100 * btj.get("cluster_theme_agreement", 0)), "btn": int(btj.get("n", 0)),
              "corr": [{"title": f'{STEPN.get(c.stage, c.stage)} · {FIXN.get(c.field, c.field)}', "ai": cut(c.ai_value, 120),
                        "fixed": cut(c.corrected_value, 120), "why": cut(c.why, 160)} for c in corr.itertuples()]}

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


def sbars(sr, labels=None):
    sr = sr[sr > 0].sort_values(ascending=False)
    return [[str((labels or {}).get(k, k)), int(v_)] for k, v_ in sr.items()]


Q = []
if len(S):
    exp = S.expectation_after.fillna("").str.lower()
    exp = exp[~exp.isin(["", "unknown", "none", "n/a"])]
    EG = {"A fix that lasts, warranty honoured": r"warrant|repair|fix|replace|work", "Money back if it goes wrong": r"refund|money|compensat",
          "The job finished properly": r"complet|clean|quality|finish|proper|satisf|good", "Someone to follow up": r"follow|support|respon|call|contact|resol"}
    gc = pd.Series({g_: int(exp.str.contains(p_).sum()) for g_, p_ in EG.items()})
    Q.append({"no": "1", "q": "What do customers expect once a booking is complete?",
              "crux": f'Above all, <b>{esc(gc.idxmax().lower())}</b>.',
              "sub": f"When that breaks, people leave: upsold or misdiagnosed posts are {rlk.get('upsold_or_misdiagnosed', 0):.1f}× and "
                     f"damage or theft {rlk.get('damage_or_theft', 0):.1f}× more common among people who left.",
              "bars": sbars(gc), "base": len(exp), "basetxt": f"{len(exp)} posts say what they expected after the job. One post can say more than one thing."})
    tr = S.trigger_timing.value_counts().drop("unknown", errors="ignore")
    Q.append({"no": "2", "q": "How and when do they decide a home service is needed?",
              "crux": f'Mostly <b>{esc(TRIGN.get(tr.idxmax(), "").lower())}</b> needs.',
              "sub": "Breakdowns are the urgent minority: little time to compare, so whoever answers first wins.",
              "bars": sbars(tr, TRIGN), "base": int(tr.sum()), "basetxt": f"{int(tr.sum())} posts say what triggered the need."})
    al = S.alternative_used.value_counts().drop(["unknown", "none"], errors="ignore")
    Q.append({"no": "3 & 5", "q": "Who do they turn to instead, and what do they do outside the app?",
              "crux": (f'First a <b>{esc(ALTL.get(al.index[0], "").lower())}</b>, then <b>{esc(ALTL.get(al.index[1], "").lower())}</b>.'
                       if len(al) > 1 else "—"),
              "sub": "Neighbours, WhatsApp groups and calling the same pro directly make up the rest.",
              "bars": sbars(al, ALTL), "base": int(al.sum()), "basetxt": f"{int(al.sum())} posts name who they used instead."})
    rr = S[S.reason_own_words.fillna("").str.len() > 3]
    ex4 = rr[rr.repeat_signal.isin(["didnt_return", "returned"])]
    Q.append({"no": "4", "q": "How do customers describe why they did or didn’t book again, in their own words?",
              "crux": "Their reasons, <b>in their own words</b>.",
              "sub": "Leavers talk about broken repairs, no-shows and support that never answers. Returners talk about one pro they trust.",
              "posts": [[cut(x.reason_own_words, 170), {"didnt_return": "Left", "returned": "Came back"}.get(x.repeat_signal, "Not said"),
                         pname(x.theme)] for x in rr.itertuples()],
              "base": len(rr), "basetxt": f"{len(rr)} posts with a reason. Showing the {len(ex4)} that say whether they came back; search to see all."})
    left = S[S.repeat_signal == "didnt_return"]
    came = S[S.repeat_signal == "returned"]
    lt = left.theme.value_counts()
    ct = came.theme.value_counts()
    Q.append({"no": "6", "q": "What separates customers who return from those who don’t?",
              "crux": f'Coming back is about <b>reliability, not price</b>.',
              "sub": f'The {len(came)} who came back praise a reliable pro and a job done right. The {len(left)} who left mostly describe '
                     f'{esc(pname(lt.index[0]).lower())} and {esc(pname(lt.index[1]).lower())}.',
              "split": {"left": len(left), "came": len(came),
                        "lb": [[pname(t), int(v_)] for t, v_ in lt.head(5).items()],
                        "cb": [[pname(t), int(v_)] for t, v_ in ct.head(3).items()]},
              "base": len(left) + len(came), "basetxt": f"{len(left)} posts say they stopped, {len(came)} say they came back."})
    cs = S[~S.category.fillna("unknown").isin(["unknown", "multiple"]) & ~S.theme.isin(["other", "positive_experience_loyalty"])]
    bigc = cs.category.value_counts()
    bigc = bigc[bigc >= 8]
    # City is only known for some posts. Merge spelling variants ("delhi" = "Delhi") and pool places with
    # under 3 posts into "Other places", so every city button has a readable base.
    _cty = S.city.where(S.city.notna() & (S.city.astype(str).str.lower() != "unknown")).astype("string").str.strip().str.title()
    _cvc = _cty.value_counts()
    _cty = _cty.where(~_cty.isin(_cvc[_cvc < 3].index), "Other places")
    city = _cty.value_counts()
    city = pd.concat([city.drop("Other places", errors="ignore"), city.reindex(["Other places"]).dropna()]).astype(int)
    othc = sorted(_cvc[_cvc < 3].index.tolist())
    _cp = S.assign(cityn=_cty)[_cty.notna()]
    cposts = [[str(r.cityn), CATL.get(r.category, "Not clear"),
               "" if r.theme in ("other", "positive_experience_loyalty") else pname(r.theme),
               FOUND.get(r.found_uc_via, ""), cut(r.text, 260), {'reddit': 'Reddit', 'play_store': 'Google Play', 'app_store': 'App Store', 'youtube': 'YouTube'}.get(r.source, r.source),
               {"didnt_return": "Left", "returned": "Came back"}.get(r.repeat_signal, "")]
              for r in _cp.itertuples()]
    found = S.found_uc_via.value_counts().drop("unknown", errors="ignore")
    Q.append({"no": "7", "q": "How do these patterns differ by service, city, household and how customers found UC?",
              "crux": "The main problem <b>changes by service</b>.",
              "sub": "Repairs lose people to poor work and upselling; cleaning, water purifiers and the app lose them to support problems. City, household and "
                     "how people found the app are rarely mentioned, so they go to interviews.",
              "svc": [[CATL.get(c, c), pname(cs[cs.category == c].theme.value_counts().index[0]),
                       int(cs[cs.category == c].theme.value_counts().iloc[0]), int(n_)] for c, n_ in bigc.items()],
              "city": [[str(k), int(v_)] for k, v_ in city.items()], "cityn": int(city.sum()), "cposts": cposts, "othc": othc, "found": sbars(found, FOUND), "foundn": int(found.sum()),
              "base": int(bigc.sum()), "basetxt": "Services with fewer than 8 on-topic posts are left out."})
    needs = jload("unmet_needs.json")
    if needs and needs.get("needs"):
        nl = needs["needs"]
        hot = max(nl, key=lambda x: (x["leavers"] / max(x["posts"], 1), x["leavers"]))
        Q.append({"no": "8", "q": "What unmet needs come up again and again?",
                  "crux": "A booking that <b>stays booked</b>, with <b>no surprises</b>.",
                  "sub": f'“{esc(nl[0]["name"])}” comes up most ({nl[0]["posts"]} posts). “{esc(hot["name"])}” is most tied to leaving: '
                         f'{hot["leavers"]} of its {hot["posts"]} posts are from people who left. “Upfront pricing” means no surprise '
                         'charges, not lower prices.',
                  "needs": [{"name": x["name"], "what": x.get("what", ""), "posts": int(x["posts"]), "left": int(x["leavers"]),
                             "eg": (x.get("examples") or [""])[0]} for x in nl[:7]],
                  "base": int(needs.get("n_posts", 0)), "basetxt": f'{needs.get("n_posts", 0)} posts state an expectation or reason.'})
X["q"] = Q

# Part 2: the 90-day repeat metric broken into 5 parts, with the engine's evidence on each part.
if len(S):
    _cs = scores.get("churn_share", {})
    _comb = {}
    for _v, _rows in scores.get("per_view", {}).items():
        for _r in _rows:
            _comb[_r["theme"]] = _comb.get(_r["theme"], 0) + _r["score"] * _cs.get(_v, 0)
    _left = S[S.repeat_signal == "didnt_return"]
    _ct = lambda t: int((S.theme == t).sum())  # noqa: E731
    _lt = lambda t: int((_left.theme == t).sum())  # noqa: E731
    _tt = S.trigger_timing.value_counts()
    _al = S.alternative_used.value_counts()
    _ms = S.metric_step.value_counts()
    PART = {"upsold_or_misdiagnosed": 1, "damage_or_theft": 1, "warranty_refused": 1, "poor_service_quality": 1, "app_and_support_issues": 1, "infrequent_need": 2,
            "forgot_urban_company": 3, "social_recommendation": 3, "direct_professional_contact": 4,
            "pricing_and_hidden_fees": 4, "last_minute_cancellations": 5, "professional_availability_constraints": 5}
    X["tree"] = {
        "parts": [
            {"no": 1, "name": "The first booking went well", "can": "Yes",
             "ev": f'{int(_ms.get("completed", 0))} posts describe a finished job. Top problems: app & support {_ct("app_and_support_issues")}, '
                   f'poor work {_ct("poor_service_quality")}, upsold {_ct("upsold_or_misdiagnosed")}, damage or theft {_ct("damage_or_theft")}, '
                   f'warranty refused {_ct("warranty_refused")}.',
             "measure": "Ask after the job: “Is it still working? Would you book again?”"},
            {"no": 2, "name": "The need comes back within 90 days", "can": "Partly",
             "ev": f'Routine {int(_tt.get("routine_recurring", 0))} · breakdown {int(_tt.get("breakdown_urgent", 0))} · '
                   f'seasonal {int(_tt.get("seasonal", 0))}. Cleaning and salon recur; AC and repairs are seasonal or one-off.',
             "measure": "Ask: “When did you last need this, and what else did you need since?”"},
            {"no": 3, "name": "UC comes to mind", "can": "Yes",
             "ev": f'{int(_ms.get("need_arises", 0))} posts have the need but never mention UC; '
                   f'{_ct("social_recommendation")} go by a neighbour or WhatsApp tip.',
             "measure": "Ask: “Who did you think of first?” Count “who should I call?” posts that do or don’t name UC."},
            {"no": 4, "name": "UC beats the alternatives", "can": "Yes, except price",
             "ev": f'Instead they used: local provider {int(_al.get("local_provider", 0))} · another app {int(_al.get("other_platform", 0))} · '
                   f'same pro directly {int(_al.get("direct_to_same_professional", 0))} · neighbour’s pick {int(_al.get("neighbour_referral", 0))}.',
             "measure": "Ask: “What did you use instead, and why?”"},
            {"no": 5, "name": "The new booking happens and completes", "can": "Yes",
             "ev": f'Last-minute cancellations {_ct("last_minute_cancellations")} · not enough pros {_ct("professional_availability_constraints")}: '
                   'people try to rebook and fail.',
             "measure": "Ask: “Did you try to book and couldn’t get a slot, or the pro cancelled?”"}],
        "cannot": "How often a service is naturally needed (AC is seasonal, deep cleaning yearly), moving city, budget shocks, "
                  "and pros choosing to work off the app (only partly).",
        "opps": sorted([{"name": pname(t), "part": p, "score": round(_comb.get(t, 0), 2), "posts": _ct(t), "left": _lt(t),
                         "grey": t == "pricing_and_hidden_fees" or ev.get(t) == "hypothesis"}
                        for t, p in PART.items()], key=lambda x: (x["grey"], -x["score"]))}

# What the company says (shareholder letters, earnings calls) next to what customers say.
_cv = jload("company_view.json")
if _cv and _cv.get("themes"):
    _rows = []
    for t in order:
        c_ = _cv["themes"].get(t, {})
        it = (c_.get("items") or [{}])[0]
        _rows.append({"name": pname(t), "cust": int(cnt.get(t, 0)), "co": int(c_.get("n", 0)), "says": it.get("says", ""),
                      "src": f'{it.get("doc", "")}, p.{it.get("page", "")}' if it else "", "url": it.get("url", "")})
    _rr = _cv["themes"].get("repeat_and_retention", {})
    X["company"] = {"docs": _cv.get("docs", []), "pending": _cv.get("pending_docs", []), "paragraphs": int(_cv.get("paragraphs", 0)),
                    "on": int(_cv.get("on_customer_themes", 0)), "rows": _rows,
                    "retention": [{"says": x["says"], "src": f'{x["doc"]}, p.{x["page"]}', "url": x["url"]}
                                  for x in (_rr.get("items") or [])[:3]]}

# How well each brief question is answered: posts behind the answer, and a plain strength mark.
_hh = int((~S.household_type.fillna("unknown").isin(["unknown", "none"])).sum()) if len(S) and "household_type" in S else 0
_next = {"1": "Interviews: ask what “done” looks like for them",
         "2": "Interviews: walk through the last time something broke",
         "3 & 5": "Tag Reddit replies under “who should I call?” threads",
         "4": "Enough to quote; interviews add depth",
         "6": "Few say they came back, and those who do mostly just praise: needs UC’s booking data",
         "7": f"Service is solid; city is thin; household ({_hh} posts) and how they found UC go to interviews",
         "8": "Enough to rank the needs"}
X["cov"] = [{"no": q["no"], "q": q["q"], "base": int(q.get("base", 0)),
             "level": "Strong" if q.get("base", 0) >= 150 else ("Partial" if q.get("base", 0) >= 50 else "Thin"),
             "next": _next.get(q["no"], "")} for q in Q]

n_lab = int(c6.get("labelled", 1000))
n_rel = int(L.relevant.fillna(False).astype(bool).sum()) if len(L) and "relevant" in L else 432
n_sc = int(S.shape[0]) if len(S) else 409
X["warn"] = {"clean": int(c2.get("clean_total", 0)), "lab": n_lab, "rel": n_rel, "sc": n_sc,
             "left": int((S.repeat_signal == "didnt_return").sum()) if len(S) else 51,
             "gold": round(c8.get("golden_overall", 0.736) * 100)}

_tpl = Path(__file__).parent / "assets" / "explore_slides.html"
if _tpl.exists():
    components.html(_tpl.read_text(encoding="utf-8").replace("__DATA__", json.dumps(X, ensure_ascii=False).replace("</", "<\\/")),
                    height=690, scrolling=False)

html(FOOT)
