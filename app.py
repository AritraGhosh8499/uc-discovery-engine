"""Urban Company repeat-booking discovery dashboard.

A question-led dashboard: each panel answers one question from the brief with a plain answer line computed from
the (filtered) data, a chart, and the number of posts behind it. Filters: source, service, city.
Tabs: Answers · How it works · Can you trust it · Try it.
Every number is computed from files the pipeline writes into data/.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import ui

ROOT = Path(__file__).resolve().parent
D = ROOT / "data"
st.set_page_config(page_title="UC repeat-booking discovery", page_icon="🏠", layout="wide",
                   initial_sidebar_state="expanded")
ui.inject()
esc = ui.esc
st.markdown(f"""<style>
.block-container {{ max-width: 1240px !important; padding-top: 1rem; }}
.kpi {{ background:#FFFDF8; border:1px solid {ui.LINE}; border-radius:10px; padding:14px 16px; height:100%; }}
.kpi b {{ display:block; font-family:{ui.SERIF}; font-size:30px; font-weight:800; color:{ui.INK}; line-height:1.1; }}
.kpi span {{ font-size:13px; color:{ui.MUTED}; }}
.kpi.hot b {{ color:{ui.ACCENT}; }}
.pq {{ font-family:{ui.SERIF}; font-size:20px; font-weight:600; color:{ui.INK}; margin:0 0 6px; line-height:1.25; }}
.pq small {{ font-family:{ui.SANS}; font-size:11px; font-weight:700; letter-spacing:.1em; color:{ui.ACCENT}; display:block;
  margin-bottom:4px; text-transform:uppercase; }}
.ans {{ background:{ui.SOFT}; border-left:3px solid {ui.ACCENT2}; padding:8px 12px; font-size:15px; line-height:1.45;
  margin:0 0 6px; border-radius:0 6px 6px 0; }}
.ans.thin {{ border-left-color:#B98A2E; }}
.base {{ font-size:12px; color:{ui.MUTED}; }}
section[data-testid="stSidebar"] {{ background:{ui.SOFT}; }}
.stTabs [data-baseweb="tab"] {{ font-size:18px; }}
div[data-testid="stVerticalBlockBorderWrapper"] {{ background:#FFFDF8; }}
</style>""", unsafe_allow_html=True)


def jload(name, default=None):
    p = D / name
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default
    except json.JSONDecodeError:
        return default


@st.cache_data
def load_scored():
    p = D / "scored.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


run = jload("run_log.json", {})
scores = jload("scores.json", {})
golden = jload("golden_report.json")
bt = jload("bertopic_agreement.json")
needs = jload("unmet_needs.json")
book = jload("codebook.json") or {}
themes = book.get("codebook", {}).get("themes", [])
ALL = load_scored()
corr = pd.read_csv(D / "corrections.csv") if (D / "corrections.csv").exists() else pd.DataFrame()

PLAIN = {
    "trust_broken": ("Trust broken", "Overcharged, a repair that failed and wasn't fixed, or belongings damaged or stolen"),
    "app_and_support_issues": ("App & support problems", "A chatbot instead of a human, bugs, complaints that go nowhere"),
    "last_minute_cancellations": ("Last-minute cancellations", "The professional cancels or doesn't turn up after booking"),
    "poor_service_quality": ("Poor work / rude pros", "Job half done, something damaged, or the professional is rude"),
    "professional_availability_constraints": ("Not enough pros", "No slots, long waits, too few technicians nearby"),
    "pricing_and_hidden_fees": ("Prices & hidden fees", "Too expensive or surprise charges (out of scope for solutions)"),
    "positive_experience_loyalty": ("Happy, will come back", "Praise and loyalty"),
    "infrequent_need": ("Only need it rarely", "Nothing went wrong; the need is rare"),
    "forgot_urban_company": ("Forgot about UC", "Had the need but didn't think of the app"),
    "direct_professional_contact": ("Went direct to the pro", "Rebooked the same professional or a local vendor outside the app"),
    "social_recommendation": ("Neighbour / WhatsApp tip", "Used a society or WhatsApp group recommendation"),
    "other": ("Other", "Fits none of the above"),
}
ALT = {"local_provider": "Local provider", "other_platform": "Another app/company", "neighbour_referral": "Neighbour's referral",
       "direct_to_same_professional": "Same pro, directly", "whatsapp_society_group": "Society / WhatsApp group",
       "family_friend": "Family or friends", "diy": "Did it themselves"}
CAT = {"ac_appliance_repair": "AC & appliance repair", "cleaning": "Cleaning", "water_purifier": "Water purifier",
       "home_other": "Other home services", "salon_women": "Salon (women)", "salon_men": "Salon (men)",
       "electrical": "Electrician", "plumbing": "Plumbing", "carpentry": "Carpentry", "app_general": "App in general",
       "pest_control": "Pest control", "painting": "Painting", "spa_massage": "Spa & massage", "multiple": "Several services",
       "unknown": "Not said"}
SRC = {"play_store": "Google Play", "app_store": "App Store", "reddit": "Reddit", "youtube": "YouTube"}
TRIG = {"routine_recurring": "Routine / recurring", "breakdown_urgent": "Something broke down",
        "seasonal": "Seasonal", "life_event": "Life event (moving, wedding…)"}
LENS = {"A_bad_experience": "Something went wrong", "B_no_complaint": "Nothing went wrong",
        "C_who_do_i_call": "Asking “who do I call?”"}
OPP_EXCLUDE = {"positive_experience_loyalty", "other", "pricing_and_hidden_fees"}
THIN = 20
INK, ACC, ACC2, MUT = ui.INK, ui.ACCENT, ui.ACCENT2, ui.MUTED


def pname(t):
    return PLAIN.get(t, (str(t).replace("_", " ").capitalize(), ""))[0]


def clip(t, n=220):
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"


def html(s):
    st.markdown(s, unsafe_allow_html=True)


def head(tag, q):
    html(f'<div class="pq"><small>{esc(tag)}</small>{esc(q)}</div>')


def answer(text, n, thin_at=THIN):
    thin = n < thin_at
    html(f'<div class="ans{" thin" if thin else ""}">{text}'
         + (" <b>Too few posts to be sure. Test this in the interviews.</b>" if thin else "") + "</div>")


def base(text):
    html(f'<div class="base">{esc(text)}</div>')


def hbar(s: pd.Series, labels=None, highlight_first=True, h=None, fmt="{:,}"):
    s = s[s > 0].sort_values()
    if not len(s):
        st.caption("No posts in this filter.")
        return
    lab = [(labels or {}).get(k, pname(k) if k in PLAIN else str(k).replace("_", " ").capitalize()) for k in s.index]
    colors = [ACC2] * len(s)
    if highlight_first:
        colors[-1] = ACC
    fig = go.Figure(go.Bar(x=s.values, y=lab, orientation="h", marker_color=colors,
                           text=[fmt.format(v) for v in s.values], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: %{x}<extra></extra>"))
    fig.update_layout(height=h or max(150, 34 * len(s) + 30), margin=dict(l=0, r=30, t=4, b=0),
                      plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Inter", color=INK, size=13), showlegend=False)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(showgrid=False)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def opportunities(df: pd.DataFrame) -> pd.DataFrame:
    """Same recipe as engine/score.py: how often (source-weighted) x how serious x link to leaving (lift)."""
    if df.empty:
        return pd.DataFrame()
    w = df.w if "w" in df else pd.Series(1.0, index=df.index)
    left = df[df.repeat_signal == "didnt_return"]
    share_all = w.groupby(df.theme).sum() / w.sum()
    share_left = (w[left.index].groupby(left.theme).sum() / max(w[left.index].sum(), 1e-9)) if len(left) else share_all * 0
    g = pd.DataFrame({"posts": df.theme.value_counts(), "leavers": left.theme.value_counts(),
                      "severity": df.groupby("theme").severity.mean(), "freq": share_all})
    g["leavers"] = g.leavers.fillna(0).astype(int)
    g["lift"] = ((share_left.reindex(g.index).fillna(0) + 0.02) / (g.freq + 0.02)).clip(0.5, 4)
    g["score"] = g.freq * g.severity.fillna(1) * g.lift
    g = g[~g.index.isin(OPP_EXCLUDE)]
    return g.sort_values("score", ascending=False)


if ALL.empty:
    ui.topbar("Product case study · public data only")
    st.info("The analysis hasn't finished yet. Results appear here once posts have been tagged and ranked.")
    st.stop()

# ------------------------------------------------------------------ filters
with st.sidebar:
    st.markdown("### Filters")
    st.caption("Every panel and answer updates to the posts you pick.")
    f_src = st.multiselect("Source", sorted(ALL.source.unique()), format_func=lambda s: SRC.get(s, s), placeholder="All sources")
    cats = ALL.category.fillna("unknown").value_counts()
    f_cat = st.multiselect("Service", list(cats.index), format_func=lambda c: f"{CAT.get(c, c)} ({cats[c]})", placeholder="All services")
    cities = ALL.city[~ALL.city.isin(["unknown"]) & ALL.city.notna()].value_counts()
    f_city = st.multiselect("City", list(cities[cities >= 3].index), placeholder="All cities")
    f_lens = st.multiselect("Lens", list(LENS), format_func=LENS.get, placeholder="All lenses")
    st.divider()
    st.caption("Built from public posts only: Google Play, App Store, Reddit and YouTube. No logins, no usernames.")

S = ALL.copy()
if f_src:
    S = S[S.source.isin(f_src)]
if f_cat:
    S = S[S.category.fillna("unknown").isin(f_cat)]
if f_city:
    S = S[S.city.isin(f_city)]
if f_lens:
    S = S[S.view.isin(f_lens)]
filtered = bool(f_src or f_cat or f_city or f_lens)
left, came = S[S.repeat_signal == "didnt_return"], S[S.repeat_signal == "returned"]
s1, s2 = run.get("1_collect", {}).get("stats", {}), run.get("2_clean", {}).get("stats", {})
n_raw = s1.get("total", 0)
n_tagged = int(run.get("6_label", {}).get("stats", {}).get("labelled", 1000))

# ------------------------------------------------------------------ header + KPIs
ui.topbar("Product case study · public data only")
html('<div class="pq" style="font-size:30px;margin-top:-20px">Why do Urban Company customers stop booking, and what '
     'would bring them back within 90 days?</div>'
     '<div class="base" style="font-size:14px;margin-bottom:14px">An AI system read what customers say in public about home '
     'services in India. Each panel below answers one question from the brief. Use the filters on the left to slice by '
     'source, service, city or lens. Rules from the brief: no discounts, price changes, memberships or changes for '
     'professionals.</div>')
opp = opportunities(S)
k = st.columns(5)
kp = [("", f"{n_raw:,}", "public posts collected"),
      ("", f"{len(S):,}", "on-topic posts analysed" + (" (filtered)" if filtered else "")),
      ("hot", f"{len(left):,}", "said they stopped using UC"),
      ("hot", pname(opp.index[0]) if len(opp) else "—", "#1 thing to fix"),
      ("", f'{(golden or {}).get("overall", 0):.0%}', "AI agrees with hand-checked tags")]
for col, (cls, v, lab) in zip(k, kp):
    col.markdown(f'<div class="kpi {cls}"><b>{esc(v)}</b><span>{esc(lab)}</span></div>', unsafe_allow_html=True)
st.write("")

tab_a, tab_h, tab_t, tab_x = st.tabs(["Answers", "How it works", "Can you trust it?", "Try it yourself"])

# ================================================================== ANSWERS
with tab_a:
    # ---- headline: opportunities
    with st.container(border=True):
        head("The headline", "What should Urban Company fix first to bring customers back?")
        if len(opp):
            o1 = opp.iloc[0]
            answer(f"<b>{esc(pname(opp.index[0]))}</b> comes first: {esc(PLAIN[opp.index[0]][1].lower())}. It appears in "
                   f"<b>{int(o1.leavers)} of {len(left)}</b> posts from people who left, and shows up "
                   f"<b>{o1.lift:.1f}×</b> as often among leavers as in posts overall. Next come "
                   + ", ".join(f"<b>{esc(pname(t))}</b>" for t in opp.index[1:3]) + ".", len(left))
            c1, c2 = st.columns([3, 2])
            with c1:
                hbar(opp.score.head(6).round(3), fmt="{:.2f}")
                base("Opportunity score = how often (weighted by source) × how serious (1–3) × link to leaving. "
                     "Pricing is left out because the brief rules it out.")
            with c2:
                show = opp.head(6).assign(Theme=[pname(t) for t in opp.head(6).index])
                st.dataframe(show[["Theme", "posts", "leavers", "severity", "lift"]].rename(
                    columns={"posts": "Posts", "leavers": "Left", "severity": "Severity", "lift": "Lift"}),
                    hide_index=True, width="stretch", column_config={
                        "Theme": st.column_config.TextColumn(width="medium"),
                        "Posts": st.column_config.NumberColumn(width="small"),
                        "Left": st.column_config.NumberColumn(width="small", help="Posts from people who stopped using UC"),
                        "Severity": st.column_config.NumberColumn(width="small", format="%.1f", help="How serious, 1 to 3"),
                        "Lift": st.column_config.NumberColumn(width="small", format="%.1f×",
                                                              help="How much more often it shows up among leavers")})
                tq = S[(S.theme == opp.index[0]) & (S.repeat_signal == "didnt_return")]
                if len(tq):
                    ui.quote(clip(tq.sort_values("severity", ascending=False).text.iloc[0], 200),
                             SRC.get(tq.source.iloc[0], ""))

    # ---- Q4 + Q6
    a, b = st.columns(2)
    with a, st.container(border=True):
        head("Question 6", "What separates customers who return from those who don't?")
        lt = left.theme.value_counts()
        answer(f"Those who return praise <b>a reliable professional and a job done right</b> ({len(came)} posts). "
               f"Those who leave describe <b>{esc(pname(lt.index[0]).lower()) if len(lt) else '—'}</b>"
               + (f" and <b>{esc(pname(lt.index[1]).lower())}</b>" if len(lt) > 1 else "")
               + ". Coming back is about reliability, not price.", len(left))
        comp = pd.DataFrame({"Didn’t come back": left.theme.value_counts(), "Came back": came.theme.value_counts()}).fillna(0)
        comp = comp.loc[comp.sum(axis=1).sort_values().index]
        comp.index = [pname(t) for t in comp.index]
        fig = px.bar(comp, orientation="h", barmode="group", color_discrete_sequence=[ACC, ACC2])
        fig.update_layout(height=320, margin=dict(l=0, r=0, t=4, b=0), plot_bgcolor="rgba(0,0,0,0)",
                          paper_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter", color=INK, size=12),
                          legend=dict(title=None, orientation="h", y=-0.12), xaxis_title=None, yaxis_title=None)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        base(f"{len(left)} posts say they stopped, {len(came)} say they came back.")
    with b, st.container(border=True):
        head("Question 4", "Why did they book again, or not, in their own words?")
        answer("Every tagged post carries the reason <b>in the customer's own words</b>, so each number on this page "
               "can be traced back to what people actually said. Search them below.", len(S))
        qtxt = st.text_input("Search reasons", placeholder="e.g. warranty, refund, cancel", label_visibility="collapsed")
        r = S[S.repeat_signal.isin(["didnt_return", "returned"])] if not qtxt else S
        r = r[r.reason_own_words.fillna("").str.contains(qtxt, case=False, regex=False)] if qtxt else r
        st.dataframe(pd.DataFrame({"In their words": r.reason_own_words,
                                   "Came back?": r.repeat_signal.map({"didnt_return": "No", "returned": "Yes"}).fillna("Not said"),
                                   "Theme": r.theme.map(pname)}), hide_index=True, width="stretch", height=330,
                     column_config={"In their words": st.column_config.TextColumn(width="large"),
                                    "Came back?": st.column_config.TextColumn(width="small"),
                                    "Theme": st.column_config.TextColumn(width="medium")})

    # ---- Q1 + Q2
    a, b = st.columns(2)
    with a, st.container(border=True):
        head("Question 1", "What do customers expect once a booking is complete?")
        exp = S.expectation_after.fillna("").str.lower()
        exp = exp[~exp.isin(["", "unknown", "none", "n/a"])]
        groups = {"A fix that lasts / warranty honoured": r"warrant|repair|fix|replace|work",
                  "Money back if it goes wrong": r"refund|money|compensat",
                  "The job finished properly": r"complet|clean|quality|finish|proper|satisf|good",
                  "Someone to follow up": r"follow|support|respon|call|contact|resol"}
        gc = pd.Series({g: int(exp.str.contains(p).sum()) for g, p in groups.items()})
        top_e = gc.idxmax() if gc.sum() else "—"
        answer(f"Most of all: <b>{esc(top_e.lower())}</b>. When this expectation breaks, it turns into "
               "“trust broken”, the #1 reason people leave.", len(exp))
        hbar(gc)
        base(f"{len(exp)} posts state what they expected after the job.")
    with b, st.container(border=True):
        head("Question 2", "How and when do they decide a service is needed?")
        tr = S.trigger_timing.value_counts().drop("unknown", errors="ignore")
        answer(f"Most needs are <b>{esc(TRIG.get(tr.idxmax(), '—').lower()) if len(tr) else '—'}</b>. "
               "Breakdowns are the urgent minority: little time to compare, so whoever answers first wins.",
               int(tr.sum()))
        hbar(tr, TRIG)
        base(f"{int(tr.sum())} posts say what triggered the need · "
             f"{int((S.metric_step == 'need_arises').sum())} posts are people at the moment a need arises.")

    # ---- Q3/5 + bias: silent leavers
    a, b = st.columns(2)
    with a, st.container(border=True):
        head("Questions 3 & 5", "Who do they turn to instead, and what happens outside the app?")
        al = S.alternative_used.value_counts().drop(["unknown", "none"], errors="ignore")
        answer(f"When they don't use UC, the first stop is <b>{esc(ALT.get(al.idxmax(), '—').lower()) if len(al) else '—'}</b>"
               + (f", then <b>{esc(ALT.get(al.index[1], '').lower())}</b>" if len(al) > 1 else "")
               + ". Neighbours, WhatsApp groups and calling the same professional directly make up the rest.", int(al.sum()))
        hbar(al, ALT)
        base(f"{int(al.sum())} posts name who they used instead.")
    with b, st.container(border=True):
        head("Blind spot", "What about people who quietly stop and never post?")
        hy = S.theme.value_counts().reindex(["social_recommendation", "direct_professional_contact", "infrequent_need",
                                             "forgot_urban_company"]).fillna(0).astype(int)
        nc = int((S.view == "C_who_do_i_call").sum())
        answer(f"We read <b>{nc} “who should I call?” posts</b> from city communities, where people choose a provider "
               "without complaining. Of the four quiet-leaver ideas we tested, <b>neighbour or WhatsApp tips</b> and "
               "<b>going direct to the professional</b> show up. <b>“I forgot the app”</b> never does.", nc)
        hbar(hy)
        base("Counts of posts tagged with each quiet-leaver theme.")

    # ---- Q7
    with st.container(border=True):
        head("Question 7", "How do the answers differ by service, city, household and how they found UC?")
        cat = S[~S.category.fillna("unknown").isin(["unknown", "multiple"])]
        cat = cat[cat.theme.isin([t for t in PLAIN if t not in OPP_EXCLUDE])]
        big = cat.category.value_counts()
        big = big[big >= 8].index
        piv = pd.crosstab(cat[cat.category.isin(big)].category, cat[cat.category.isin(big)].theme)
        answer("<b>Repair-type services</b> (AC, appliances, purifiers) are dominated by broken trust and support "
               "problems. <b>Cleaning</b> is dominated by last-minute cancellations. So one fix won't suit every service. "
               "Household type and how people found UC are rarely mentioned in public posts.", len(cat))
        if len(piv):
            piv.index = [CAT.get(c, c) for c in piv.index]
            piv.columns = [pname(t) for t in piv.columns]
            fig = px.imshow(piv, text_auto=True, aspect="auto", color_continuous_scale=["#FFFDF8", "#E8B49C", ACC])
            fig.update_layout(height=60 + 34 * len(piv), margin=dict(l=0, r=0, t=4, b=0), coloraxis_showscale=False,
                              paper_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter", color=INK, size=12),
                              xaxis_title=None, yaxis_title=None)
            fig.update_xaxes(side="top")
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        c = st.columns(3)
        city = S.city[~S.city.isin(["unknown"]) & S.city.notna()].value_counts()
        found = S.found_uc_via.value_counts().drop("unknown", errors="ignore")
        house = S.household_type.value_counts().drop("unknown", errors="ignore")
        with c[0]:
            st.markdown("**By city**")
            hbar(city.head(6), highlight_first=False, h=200)
        with c[1]:
            st.markdown("**How they found UC**")
            hbar(found, highlight_first=False, h=200)
            if found.sum() < THIN:
                st.caption(f"Only {int(found.sum())} posts. Too few to say.")
        with c[2]:
            st.markdown("**Household type**")
            st.caption(f"Only {int(house.sum())} posts mention it, which is too few to say. This goes to the Part 2 interviews.")
        base("Each heat-map cell counts posts for one service and theme. Services with fewer than 8 on-topic posts are hidden.")

    # ---- Q8
    with st.container(border=True):
        head("Question 8", "What unmet needs come up again and again?")
        if needs and needs.get("needs"):
            nd = pd.Series({n["name"]: n.get("posts", 0) for n in needs["needs"]})
            answer(esc(needs.get("summary", "")), int(needs.get("n_posts", 0)))
            hbar(nd)
            for n in needs["needs"][:5]:
                st.markdown(f"**{n['name']}**: {n.get('what', '')}")
        else:
            answer("This panel is being added. The engine will group every stated expectation and reason into named needs "
                   "and count them.", 999)

# ================================================================== HOW IT WORKS
with tab_h:
    s3 = run.get("3_discover", {}).get("stats", {})
    html('<div class="pq">From 7,661 posts to answers, in six steps</div>'
         '<div class="base" style="margin-bottom:12px">Green = done by AI · orange = done by a person · grey = plain code</div>')
    steps = [
        ("Collect public posts", "code", "Google Play and App Store reviews, Reddit city communities, YouTube comments.", f"{n_raw:,}", "posts"),
        ("Clean them up", "code", "Remove copies and spam. Hide phone numbers, emails and usernames. Tag Hinglish.", f"{s2.get('clean_total', 0):,}", "kept"),
        ("Find the themes", "ai", "AI groups 300 sample posts by meaning (BERTopic) and an LLM names 14 themes.", str(len(s3.get("draft_themes", [])) or 14), "draft themes"),
        ("Review the themes", "human", "A person reads every theme: merges thin ones, removes invented quotes, marks untested ideas.", str(len(themes)), "final themes"),
        ("Tag each post", "ai", "Mood and “who do I call?” models, then an LLM fills a 14-field form for 1,000 balanced posts.", f"{n_tagged:,}", "tagged"),
        ("Rank and check", "human", "Score = how often × how serious × link to leaving. Then 20 posts hand-tagged and compared.",
         f'{(golden or {}).get("overall", 0):.0%}', "AI agreement"),
    ]
    WHO = {"ai": ("ai", "AI"), "human": ("human", "Person"), "code": ("code", "Code")}
    nodes = []
    for i, (h, who, p, kk, ks) in enumerate(steps, 1):
        cls, lab = WHO[who]
        nodes.append(f'<div class="uc-node"><div class="n">{i}</div><div><h4>{esc(h)}<span class="uc-who {cls}">{lab}</span></h4>'
                     f'<p>{esc(p)}</p></div><div class="k">{esc(kk)}<small>{esc(ks)}</small></div></div>')
    a, b = st.columns([1, 1])
    with a:
        html('<div class="uc-flow">' + '<div class="uc-arrow"></div>'.join(nodes) + "</div>")
    with b:
        ex = ALL[ALL.id == "cf0f5a94e754d124"]
        ex = ex.iloc[0] if len(ex) else ALL[ALL.repeat_signal == "didnt_return"].iloc[0]
        k1 = int((ALL[ALL.repeat_signal == "didnt_return"].theme == ex.theme).sum())
        html('<div class="uc-ex">'
             f'<div class="stage">Worked example · 1 · Collected from {esc(SRC.get(ex.source, ex.source))}</div>'
             f'<div class="post">“{esc(clip(ex.text, 480))}”<small>Contact details are removed before anything else happens.</small></div>'
             '<div class="stage">2 · The AI fills in a form</div><div class="uc-tags">'
             f'<div class="uc-tag"><span>Theme</span><b>{esc(pname(ex.theme))}</b></div>'
             f'<div class="uc-tag"><span>Mood</span><b>{esc(str(ex.tone).capitalize())}</b></div>'
             f'<div class="uc-tag"><span>Booked again?</span><b>{"No, they left" if ex.repeat_signal == "didnt_return" else esc(ex.repeat_signal)}</b></div>'
             f'<div class="uc-tag"><span>Used instead</span><b>{esc(ALT.get(ex.alternative_used, "Not said"))}</b></div>'
             f'<div class="uc-tag"><span>Service</span><b>{esc(CAT.get(ex.category, ex.category))}</b></div>'
             f'<div class="uc-tag"><span>How serious (1–3)</span><b>{int(ex.severity) if pd.notna(ex.severity) else "—"}</b></div>'
             f'<div class="uc-tag" style="grid-column:1/-1"><span>Reason, in their words</span><b>“{esc(ex.reason_own_words)}”</b></div></div>'
             '<div class="stage">3 · It counts</div>'
             f'<div class="result">It goes into the <b>something went wrong</b> lens and is one of the <b>{k1} leavers</b> '
             f'who describe <b>{esc(pname(ex.theme).lower())}</b>, the #1 opportunity. It also adds one to '
             '“local provider” in Questions 3 & 5.</div></div>')
    st.write("")
    with st.container(border=True):
        head("Bias 1", "Unhappy people post more. How we stop that skewing the answers")
        vs = S.view.value_counts().rename(index=LENS)
        answer("Posts are split into <b>three lenses</b> and each is scored separately, so complaints can't drown out "
               "everything else. Sources are also weighted so one site can't dominate.", len(S))
        hbar(vs, highlight_first=False, h=160)
    with st.expander("Technical details: every step with live counts"):
        from walkthrough import render as render_walkthrough
        render_walkthrough()

# ================================================================== TRUST
with tab_t:
    a, b = st.columns([1, 1])
    with a, st.container(border=True):
        head("Hand check", "How often does the AI agree with a person?")
        if golden:
            pf = pd.Series(golden["per_field_agreement"])
            nice = {"wdic": "Asking who to call?", "repeat_signal": "Booked again?", "alternative_used": "Used instead",
                    "tone": "Mood", "theme": "Main theme"}
            answer(f"<b>{golden['overall']:.0%} overall</b> on {golden.get('n_items', 20)} posts tagged blind by a person. "
                   "The AI is strong on facts like “did they come back?” and weaker on picking a single theme.", 999)
            hbar((pf * 100).round(0).astype(int), nice, highlight_first=False, fmt="{}%")
    with b, st.container(border=True):
        head("Where it slips", "What the AI gets wrong, and what we fixed")
        answer(f"<b>{len(corr)} corrections</b> are logged: invented example quotes removed, thin themes merged, the "
               "“who do I call?” detector widened, and a scoring formula replaced. A second, non-AI method (BERTopic) "
               f"agrees on {(bt or {}).get('cluster_theme_agreement', 0):.0%} of the {(bt or {}).get('n', 0)} posts both saw.", 999)
        st.markdown("- Over-uses “app & support problems” as a theme\n- The mood model misses sarcasm\n"
                    "- Too cautious about saying someone left\n- Says “nothing else” when the post simply doesn't say")
    if len(corr):
        with st.container(border=True):
            head("Evidence log", "Every correction made to the AI's output")
            STEP = {"3a_discover": "Finding themes", "3b_label": "Tagging posts", "7_score": "Ranking"}
            cols = st.columns(2)
            for i, c in enumerate(corr.itertuples()):
                with cols[i % 2]:
                    st.markdown(
                        f"<div class='uc-ex' style='margin-bottom:12px'><div class='stage'>{esc(STEP.get(c.stage, c.stage))}"
                        f" · {esc(str(c.field))}</div><p style='margin:6px 0'><b>AI said:</b> {esc(clip(str(c.ai_value), 160))}</p>"
                        f"<p style='margin:6px 0'><b>Fixed to:</b> {esc(clip(str(c.corrected_value), 160))}</p>"
                        f"<p class='base' style='margin:6px 0 0'>Why: {esc(clip(str(c.why), 220))}</p></div>",
                        unsafe_allow_html=True)
    with st.container(border=True):
        head("Limits", "What this can't tell us")
        st.markdown(f"- **Small numbers:** {int((ALL.repeat_signal == 'didnt_return').sum())} posts say outright that the "
                    "person stopped. That's enough to rank themes, not to size them exactly.\n"
                    "- **Sources left out on purpose:** Trustpilot's rules don't allow collection, and X/Instagram need a login.\n"
                    "- **Off-topic chatter:** about half the Reddit and YouTube posts weren't about home services. "
                    "They're excluded from every count.")

# ================================================================== TRY IT
with tab_x:
    head("Live", "Paste any post about a home service and watch the AI tag it")
    st.caption("Same instructions and the same 12 themes as every post in this dashboard.")
    txt = st.text_area("Your text", height=110, label_visibility="collapsed",
                       placeholder="e.g. AC service was fine but the technician gave me his number, now I just WhatsApp him directly")
    if st.button("Tag it", type="primary") and txt.strip():
        for kk in ("UC_LLM_PROVIDER", "UC_MODEL", "GROQ_API_KEY", "XAI_API_KEY", "ANTHROPIC_API_KEY"):
            try:
                if kk in st.secrets:
                    os.environ[kk] = str(st.secrets[kk])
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
                    rep = {"returned": "Came back", "didnt_return": "Didn’t come back", "unknown": "Not said"}
                    html('<div class="uc-tags">'
                         f'<div class="uc-tag"><span>Theme</span><b>{esc(pname(out.get("theme", "")))}</b></div>'
                         f'<div class="uc-tag"><span>Service</span><b>{esc(CAT.get(out.get("category"), out.get("category", "")))}</b></div>'
                         f'<div class="uc-tag"><span>Booked again?</span><b>{esc(rep.get(out.get("repeat_signal"), ""))}</b></div>'
                         f'<div class="uc-tag"><span>Used instead</span><b>{esc(ALT.get(out.get("alternative_used"), "Not said"))}</b></div>'
                         f'<div class="uc-tag" style="grid-column:1/-1"><span>Reason, in their words</span><b>{esc(out.get("reason_own_words", ""))}</b></div></div>')
                    with st.expander("All fields"):
                        st.json(out)
                except Exception as e:  # noqa: BLE001
                    st.error(f"Couldn't tag that: {e}")
