"""Look and feel: a warm, editorial 'magazine story' (cream paper, serif headlines, terracotta + deep green)."""
from __future__ import annotations

import html

import streamlit as st

PAPER = "#FAF6EF"
INK = "#1F1B16"
MUTED = "#6E655A"
LINE = "#E6DDCF"
SOFT = "#F3ECE0"
ACCENT = "#C4532E"      # terracotta
ACCENT2 = "#2F5D50"     # deep green
SERIF = "'Fraunces', Georgia, serif"
SANS = "'Inter', system-ui, sans-serif"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;0,9..144,600;0,9..144,800;1,9..144,400;1,9..144,500&family=Inter:wght@400;500;600;700&display=swap');
html, body, .stMarkdown, .stText, button, input, p, li {{ font-family: {SANS}; }}
.stApp {{ background: {PAPER}; color: {INK}; }}
.block-container {{ padding-top: 0.6rem; padding-bottom: 5rem; max-width: 760px; }}
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], .stDeployButton {{ display: none !important; }}
h1, h2, h3, h4 {{ font-family: {SERIF} !important; color: {INK}; letter-spacing: -0.01em; font-weight: 600; }}

/* masthead */
.uc-topbar {{ display:flex; align-items:baseline; justify-content:space-between; padding: 18px 0 14px;
  border-bottom: 1px solid {INK}; margin-bottom: 6px; }}
.uc-brand {{ font-family: {SERIF}; font-weight: 600; font-size: 19px; color: {INK}; }}
.uc-brand span {{ font-family: {SERIF}; font-style: italic; font-weight: 400; color: {MUTED}; }}
.uc-pill {{ font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: {MUTED}; }}
.uc-rule2 {{ border-bottom: 1px solid {LINE}; margin-bottom: 44px; height: 4px; }}

/* hero */
.uc-eyebrow {{ font-size: 12px; font-weight: 700; letter-spacing: .16em; text-transform: uppercase; color: {ACCENT}; margin-bottom: 18px; }}
.uc-big {{ font-family: {SERIF}; font-size: 128px; font-weight: 800; line-height: .9; letter-spacing: -0.04em; color: {ACCENT}; }}
.uc-lead {{ font-family: {SERIF}; font-size: 46px; font-weight: 600; line-height: 1.08; letter-spacing: -0.02em; color: {INK}; margin: 14px 0 18px; }}
.uc-sub {{ font-size: 19px; line-height: 1.6; color: {MUTED}; margin-bottom: 8px; }}
.uc-pull {{ position: relative; font-family: {SERIF}; font-style: italic; font-size: 27px; line-height: 1.4; color: {INK};
  margin: 40px 0 10px; padding: 0 0 0 58px; }}
.uc-pull::before {{ content: "“"; position: absolute; left: -6px; top: -34px; font-size: 120px; line-height: 1;
  color: {ACCENT}; font-style: normal; font-family: {SERIF}; }}
.uc-pull small {{ display:block; font-family: {SANS}; font-style: normal; font-size: 13px; color:{MUTED}; margin-top: 12px;
  letter-spacing: .04em; }}
.uc-cue {{ display:inline-block; margin-top: 36px; font-weight: 600; color: {INK} !important; text-decoration: none !important;
  border-bottom: 1px solid {INK}; padding-bottom: 2px; font-size: 15px; }}

/* sections */
.uc-section {{ padding: 64px 0 6px; margin-top: 56px; text-align: left; position: relative; }}
.uc-section::before {{ content: "❦"; position: absolute; top: 0; left: 50%; transform: translateX(-50%); color: {ACCENT};
  font-size: 20px; }}
.uc-section h2, .uc-find h3 {{ font-family: {SERIF} !important; }}
.uc-section h2 {{ font-size: 38px; line-height: 1.12; margin: 0 0 12px; font-weight: 600; }}
.uc-takeaway {{ font-size: 19px; color: {MUTED}; margin: 0 0 26px; line-height: 1.55; }}
.uc-takeaway b {{ color: {INK}; }}

/* findings */
.uc-find {{ display:grid; grid-template-columns: 128px 1fr; gap: 24px; padding: 28px 0; border-top: 1px solid {LINE}; }}
.uc-find:last-child {{ border-bottom: 1px solid {LINE}; }}
.uc-find .num {{ font-family: {SERIF}; font-size: 52px; font-weight: 800; color: {ACCENT}; line-height: 1; letter-spacing: -0.03em; }}
.uc-find .num small {{ display:block; font-family: {SANS}; font-size: 12px; font-weight: 500; color:{MUTED}; letter-spacing: 0;
  margin-top: 10px; line-height: 1.4; }}
.uc-find h3 {{ font-size: 25px; font-weight: 600; margin: 0 0 6px; }}
.uc-find p {{ color: {MUTED}; margin: 0 0 12px; font-size: 15px; }}
.uc-pull, .uc-quote, .uc-find .q, .uc-note, .uc-foot, .uc-big, .uc-lead, .uc-find .num, .uc-step .t, .uc-step .big, .uc-dot, .uc-barrow b {{ font-family: {SERIF} !important; }}
.uc-find .q {{ font-family: {SERIF}; font-style: italic; font-size: 18px; color: {INK}; line-height: 1.5; }}
.uc-find.first .num {{ font-size: 60px; }}

/* bars, editorial */
.uc-barrow {{ display:flex; justify-content: space-between; align-items: baseline; font-size: 16px; margin-top: 16px; }}
.uc-barrow b {{ font-family: {SERIF}; font-size: 22px; font-weight: 600; }}
.uc-bar {{ height: 14px; background: transparent; border-bottom: 1px solid {LINE}; margin: 6px 0 4px; position: relative; }}
.uc-bar > div {{ height: 14px; background: {ACCENT2}; opacity: .85; }}
.uc-bar.top > div {{ background: {ACCENT}; opacity: 1; }}
.uc-note {{ font-family: {SERIF}; font-style: italic; color: {ACCENT}; font-size: 16px; margin: 2px 0 6px; }}

/* sample tag */
.uc-sample {{ display:inline-block; font-size: 12px; font-weight: 600; color: #7A5A12; background: #F6E7BF;
  border-radius: 3px; padding: 5px 10px; margin-bottom: 20px; letter-spacing: .02em; }}

/* timeline stepper */
.uc-steps {{ display:flex; gap: 0; overflow-x:auto; padding: 8px 2px 18px; }}
.uc-step {{ flex: 1 1 0; min-width: 92px; position: relative; padding-right: 10px; }}
.uc-step:not(:last-child)::after {{ content:""; position:absolute; top: 21px; left: 50px; right: 4px;
  border-top: 2px dashed {LINE}; }}
.uc-step.done:not(:last-child)::after {{ border-top: 2px solid {INK}; }}
.uc-dot {{ width: 42px; height: 42px; border-radius: 50%; display:flex; align-items:center; justify-content:center;
  font-family: {SERIF}; font-size: 20px; font-weight: 600; color: {MUTED}; background:{PAPER};
  border: 1.5px solid {LINE}; position:relative; z-index:1; transform: rotate(-3deg); }}
.uc-step.done .uc-dot {{ background: {INK}; border-color:{INK}; color: {PAPER}; }}
.uc-step.running .uc-dot {{ background: {ACCENT}; border-color: {ACCENT}; color: #fff; animation: ucpulse 1.6s infinite; }}
.uc-step.paused .uc-dot {{ background: {SOFT}; border: 1.5px dashed {ACCENT}; color: {ACCENT}; }}
.uc-step.paused .big {{ color:{ACCENT}; }}
@keyframes ucpulse {{ 0% {{ box-shadow: 0 0 0 0 rgba(196,83,46,.35); }} 100% {{ box-shadow: 0 0 0 14px rgba(196,83,46,0); }} }}
.uc-step .n {{ display:none; }}
.uc-step .t {{ font-family: {SERIF}; font-size: 16px; font-weight: 600; color:{INK}; margin-top: 12px; line-height: 1.2; }}
.uc-step .big {{ font-family: {SERIF}; font-size: 22px; font-weight: 800; color:{INK}; margin-top: 6px; line-height:1.1; }}
.uc-step.running .big {{ color:{ACCENT}; }}
.uc-step .s {{ font-size: 12px; color:{MUTED}; margin-top: 2px; line-height:1.35; }}
.uc-step.todo .t, .uc-step.todo .big {{ color: #B9AE9F; }}

.uc-quote {{ font-family: {SERIF}; font-style: italic; border-left: 2px solid {ACCENT}; padding: 2px 0 2px 16px;
  margin: 12px 0; color:{INK}; font-size: 17px; line-height: 1.5; }}
.uc-quote small {{ display:block; font-family:{SANS}; font-style: normal; color:{MUTED}; font-size: 12px; margin-top: 4px; }}
.uc-badge {{ display:inline-block; font-size:12px; font-weight:500; padding:3px 10px; border-radius:999px;
  background:{SOFT}; color:{INK}; margin: 0 6px 6px 0; border: 1px solid {LINE}; }}
.uc-foot {{ color:{MUTED}; font-size: 13px; text-align:center; padding: 64px 0 0; border-top: 1px solid {LINE}; margin-top: 64px;
  font-family: {SERIF}; font-style: italic; }}


/* problem framing */
.uc-q {{ font-family: {SERIF}; font-size: 44px; font-weight: 600; line-height: 1.1; letter-spacing: -0.02em; margin: 6px 0 18px; }}
.uc-facts {{ display:grid; grid-template-columns: repeat(4, 1fr); gap: 0; border-top: 1px solid {INK}; border-bottom: 1px solid {LINE};
  margin: 26px 0 0; }}
.uc-facts > div {{ padding: 14px 12px 14px 0; }}
.uc-facts b {{ display:block; font-family: {SERIF}; font-size: 30px; font-weight: 800; color: {INK}; line-height: 1.1; }}
.uc-facts span {{ font-size: 13px; color: {MUTED}; line-height: 1.35; display:block; margin-top: 4px; }}
.uc-rule {{ border-left: 3px solid {ACCENT2}; background: {SOFT}; padding: 12px 16px; margin: 18px 0 0; font-size: 15px; color: {INK}; }}

/* ranked reasons */
.uc-reason {{ padding: 22px 0; border-top: 1px solid {LINE}; display:grid; grid-template-columns: 44px 1fr; gap: 14px; }}
.uc-reason:last-child {{ border-bottom: 1px solid {LINE}; }}
.uc-reason .rk {{ font-family: {SERIF}; font-size: 34px; font-weight: 800; color: {ACCENT}; line-height: 1; }}
.uc-reason h3 {{ font-family: {SERIF} !important; font-size: 23px; margin: 0 0 4px; font-weight: 600; }}
.uc-reason .what {{ color: {MUTED}; font-size: 15px; margin: 0 0 10px; }}
.uc-reason .meter {{ display:flex; align-items:center; gap: 10px; font-size: 14px; color: {INK}; margin: 0 0 10px; }}
.uc-reason .track {{ flex: 1; height: 10px; background: {SOFT}; border-radius: 5px; overflow: hidden; max-width: 320px; }}
.uc-reason .track > div {{ height: 100%; background: {ACCENT}; border-radius: 5px; }}
.uc-reason .q {{ font-family: {SERIF}; font-style: italic; font-size: 17px; line-height: 1.5; color: {INK}; }}

/* flow diagram */
.uc-flow {{ display:flex; flex-direction: column; gap: 0; margin: 8px 0 0; }}
.uc-node {{ display:grid; grid-template-columns: 54px 1fr auto; gap: 14px; align-items: start; background: #FFFDF8;
  border: 1px solid {LINE}; border-radius: 10px; padding: 14px 16px; }}
.uc-node .n {{ width: 40px; height: 40px; border-radius: 50%; background: {INK}; color: {PAPER}; display:flex; align-items:center;
  justify-content:center; font-family: {SERIF}; font-weight: 700; font-size: 18px; }}
.uc-node h4 {{ font-family: {SERIF} !important; font-size: 19px; margin: 0 0 2px; font-weight: 600; }}
.uc-node p {{ margin: 0; color: {MUTED}; font-size: 14px; line-height: 1.45; }}
.uc-node .k {{ font-family: {SERIF}; font-size: 24px; font-weight: 800; color: {ACCENT2}; text-align: right; line-height: 1.1; white-space: nowrap; }}
.uc-node .k small {{ display:block; font-family: {SANS}; font-size: 11px; font-weight: 500; color: {MUTED}; }}
.uc-who {{ display:inline-block; font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; padding: 2px 8px;
  border-radius: 999px; margin-left: 8px; vertical-align: 2px; }}
.uc-who.ai {{ background: #E3EEEA; color: {ACCENT2}; }}
.uc-who.human {{ background: #F6E1D6; color: #9A3D1F; }}
.uc-who.code {{ background: {SOFT}; color: {MUTED}; }}
.uc-arrow {{ height: 26px; margin-left: 35px; border-left: 2px solid {INK}; position: relative; }}
.uc-arrow::after {{ content: ""; position: absolute; left: -6px; bottom: -1px; border: 5px solid transparent; border-top: 7px solid {INK}; }}

/* worked example */
.uc-ex {{ border: 1.5px solid {INK}; border-radius: 12px; padding: 20px; background: #FFFDF8; margin-top: 10px; }}
.uc-ex .stage {{ font-size: 12px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: {ACCENT}; margin: 18px 0 8px; }}
.uc-ex .stage:first-child {{ margin-top: 0; }}
.uc-ex .post {{ font-family: {SERIF}; font-size: 17px; line-height: 1.55; color: {INK}; }}
.uc-ex .post small {{ display:block; font-family: {SANS}; font-size: 12px; color: {MUTED}; margin-top: 6px; }}
.uc-tags {{ display:grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 8px; }}
.uc-tag {{ background: {SOFT}; border-radius: 8px; padding: 10px 12px; }}
.uc-tag span {{ display:block; font-size: 12px; color: {MUTED}; }}
.uc-tag b {{ font-size: 16px; color: {INK}; }}
.uc-ex .result {{ background: {INK}; color: {PAPER}; border-radius: 8px; padding: 12px 14px; font-size: 15px; }}
.uc-ex .result b {{ color: #F2B49A; }}

/* plain lists */
.uc-list {{ margin: 6px 0 0; padding: 0; list-style: none; }}
.uc-list li {{ padding: 12px 0; border-top: 1px solid {LINE}; font-size: 16px; line-height: 1.5; }}
.uc-list li b {{ font-family: {SERIF}; }}
.uc-list li span {{ display:block; color: {MUTED}; font-size: 14px; }}
.uc-agree {{ display:grid; grid-template-columns: 1fr auto; gap: 6px 16px; font-size: 15px; margin: 8px 0 6px; }}
.uc-agree b {{ font-family: {SERIF}; font-size: 18px; text-align: right; font-variant-numeric: tabular-nums; }}
.uc-alt {{ display:grid; grid-template-columns: minmax(0,1fr) 120px 28px; align-items:center; gap: 10px; font-size: 15px; padding: 6px 0; }}
.uc-alt .track {{ height: 10px; background: {SOFT}; border-radius: 5px; overflow: hidden; }}
.uc-alt .track > div {{ height: 100%; background: {ACCENT2}; }}
.uc-alt b {{ text-align: right; font-variant-numeric: tabular-nums; }}

/* streamlit widgets, calmed down */
div[data-testid="stExpander"] {{ border: 0; border-top: 1px solid {LINE}; border-radius: 0; background: transparent; }}
div[data-testid="stExpander"] details {{ border: 0 !important; }}
div[data-testid="stExpander"] details summary p {{ font-family: {SERIF}; font-weight: 600; font-size: 17px; }}
div[data-testid="stMetric"] {{ background: transparent; border-top: 2px solid {INK}; border-radius: 0; padding: 12px 0 0; }}
div[data-testid="stMetricValue"] {{ font-family: {SERIF}; font-weight: 800; color: {ACCENT}; }}
div[data-testid="stMetricLabel"] p {{ font-size: 13px; color: {MUTED}; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 18px; border-bottom: 1px solid {LINE}; }}
.stTabs [data-baseweb="tab"] {{ height: 44px; padding: 0; font-family: {SERIF}; font-size: 17px; background: transparent; }}
.stTabs [data-baseweb="tab-highlight"] {{ background-color: {ACCENT}; }}
.stButton > button[kind="primary"] {{ background: {INK}; color: {PAPER}; border: 0; border-radius: 2px; padding: 10px 24px; font-weight: 600; }}
.stButton > button[kind="primary"]:hover {{ background: {ACCENT}; }}
textarea {{ border-radius: 2px !important; background: #FFFDF8 !important; font-family: {SERIF} !important; font-size: 17px !important; }}
button[data-testid="stPopoverButton"] {{ background: transparent; border: 0; color: {MUTED}; text-decoration: underline; padding-left: 0; }}

div[data-testid="stAlert"] > div {{ background: {SOFT} !important; color: {INK} !important; border-radius: 2px;
  border-left: 3px solid {ACCENT}; font-family: {SERIF}; font-style: italic; }}
@media (max-width: 760px) {{
  .uc-big {{ font-size: 84px; }} .uc-lead {{ font-size: 32px; }} .uc-pull {{ font-size: 21px; padding-left: 40px; }}
  .uc-pull::before {{ font-size: 84px; top: -22px; }}
  .uc-find {{ grid-template-columns: 1fr; gap: 6px; }} .uc-section h2 {{ font-size: 30px; }}
  .uc-q {{ font-size: 32px; }} .uc-facts {{ grid-template-columns: repeat(2, 1fr); }}
  .uc-node {{ grid-template-columns: 44px 1fr; }} .uc-node .k {{ grid-column: 2; text-align: left; }}
  .uc-tags {{ grid-template-columns: 1fr; }} .uc-alt {{ grid-template-columns: minmax(0,1fr) 80px 28px; }}
}}
</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def topbar(pill: str = "PM case study"):
    st.markdown(f'<div class="uc-topbar"><div class="uc-brand">Urban Company <span>· a repeat-booking story</span></div>'
                f'<div class="uc-pill">{html.escape(pill)}</div></div><div class="uc-rule2"></div>',
                unsafe_allow_html=True)


def quote(text: str, meta: str = ""):
    st.markdown(f'<div class="uc-quote">{html.escape(text)}' + (f"<small>{html.escape(meta)}</small>" if meta else "")
                + "</div>", unsafe_allow_html=True)


def esc(s) -> str:
    return html.escape(str(s))
