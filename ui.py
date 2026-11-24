"""Look and feel: clean black-and-white, lots of space, rounded cards, one accent colour."""
from __future__ import annotations

import html

import streamlit as st

ACCENT = "#6E42E5"
INK = "#0F0F0F"
MUTED = "#6B6B6B"
LINE = "#ECECEC"
SOFT = "#F7F7F8"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea {{ font-family: 'Inter', sans-serif !important; }}
.stApp {{ background: #FFFFFF; }}
.block-container {{ padding-top: 0.6rem; padding-bottom: 5rem; max-width: 900px; }}
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], .stDeployButton {{ display: none !important; }}
h1, h2, h3 {{ color: {INK}; letter-spacing: -0.02em; }}
h2 {{ font-weight: 700; }}

.uc-topbar {{ display:flex; align-items:center; justify-content:space-between; padding: 14px 0 18px;
  border-bottom: 1px solid {LINE}; margin-bottom: 28px; }}
.uc-brand {{ font-weight: 800; font-size: 18px; color: {INK}; letter-spacing:-0.01em; }}
.uc-brand span {{ color: {MUTED}; font-weight: 500; }}
.uc-pill {{ font-size: 12px; font-weight:600; color:{ACCENT}; background: #F1ECFD; padding: 6px 12px; border-radius: 999px; }}

.uc-hero h1 {{ font-size: 44px; line-height: 1.08; font-weight: 800; margin: 0 0 12px; }}
.uc-hero p {{ font-size: 18px; color: {MUTED}; max-width: 760px; margin: 0 0 26px; }}

.uc-kpis {{ display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 14px; margin: 6px 0 34px; }}
.uc-kpi {{ background:{SOFT}; border-radius: 18px; padding: 18px 20px; }}
.uc-kpi .v {{ font-size: 30px; font-weight: 800; color:{INK}; line-height:1.1; }}
.uc-kpi .l {{ font-size: 13px; color:{MUTED}; margin-top: 6px; }}

.uc-steps {{ display:flex; gap: 0; overflow-x:auto; padding: 4px 2px 18px; scroll-snap-type: x mandatory; }}
.uc-step {{ flex: 1 1 0; min-width: 104px; scroll-snap-align: start; position: relative; padding-right: 12px; }}
.uc-step:not(:last-child)::after {{ content:""; position:absolute; top: 23px; left: 54px; right: 0; height: 2px; background:{LINE}; }}
.uc-step.done:not(:last-child)::after {{ background: {INK}; }}
.uc-dot {{ width: 48px; height: 48px; border-radius: 50%; display:flex; align-items:center; justify-content:center;
  font-size: 20px; background:#fff; border: 2px solid {LINE}; position:relative; z-index:1; }}
.uc-step.done .uc-dot {{ border-color:{INK}; }}
.uc-step.running .uc-dot {{ border-color:{ACCENT}; box-shadow: 0 0 0 6px #EFE9FD; animation: ucpulse 1.4s infinite; }}
@keyframes ucpulse {{ 0% {{ box-shadow: 0 0 0 0 #E2D8FC; }} 100% {{ box-shadow: 0 0 0 12px rgba(110,66,229,0); }} }}
.uc-step .n {{ font-size: 11px; font-weight:700; color:{MUTED}; text-transform: uppercase; letter-spacing: .06em; margin-top: 12px; }}
.uc-step .t {{ font-size: 15px; font-weight: 700; color:{INK}; margin-top: 2px; }}
.uc-step .big {{ font-size: 22px; font-weight: 800; color:{INK}; margin-top: 8px; line-height:1.1; }}
.uc-step.running .big {{ color:{ACCENT}; }}
.uc-step .s {{ font-size: 12px; color:{MUTED}; margin-top: 2px; line-height:1.35; }}
.uc-step.todo .t, .uc-step.todo .big {{ color: #B5B5B5; }}

.uc-card {{ border: 1px solid {LINE}; border-radius: 20px; padding: 22px 24px; background:#fff; margin-bottom: 14px; }}
.uc-quote {{ border-left: 3px solid {ACCENT}; padding: 4px 0 4px 14px; margin: 10px 0; color:{INK}; font-size: 15px; }}
.uc-quote small {{ display:block; color:{MUTED}; font-size: 12px; margin-top: 4px; }}
.uc-badge {{ display:inline-block; font-size:11px; font-weight:700; padding:3px 9px; border-radius:999px;
  background:{SOFT}; color:{INK}; margin-right:6px; }}
.uc-badge.accent {{ background:#F1ECFD; color:{ACCENT}; }}

div[data-testid="stExpander"] {{ border: 1px solid {LINE}; border-radius: 16px; }}
div[data-testid="stExpander"] details summary p {{ font-weight: 600; font-size: 15px; }}
div[data-testid="stMetric"] {{ background:{SOFT}; border-radius: 16px; padding: 14px 16px; }}
div[data-testid="stMetricValue"] {{ font-weight: 800; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 6px; border-bottom: 1px solid {LINE}; }}
.stTabs [data-baseweb="tab"] {{ height: 44px; padding: 0 14px; border-radius: 10px 10px 0 0; font-weight: 600; }}
.stTabs [aria-selected="true"] {{ color: {INK} !important; }}
.stTabs [data-baseweb="tab-highlight"] {{ background-color: {INK}; }}
.stButton > button[kind="primary"] {{ background: {INK}; border: 0; border-radius: 12px; padding: 10px 22px; font-weight: 700; }}
.stButton > button[kind="primary"]:hover {{ background: {ACCENT}; }}
textarea {{ border-radius: 14px !important; }}

.uc-eyebrow {{ font-size: 12px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: {ACCENT}; margin-bottom: 14px; }}
.uc-big {{ font-size: 96px; font-weight: 800; line-height: .95; letter-spacing: -0.04em; color: {INK}; }}
.uc-lead {{ font-size: 40px; font-weight: 800; line-height: 1.1; letter-spacing: -0.03em; color: {INK}; margin: 10px 0 16px; }}
.uc-sub {{ font-size: 19px; line-height: 1.55; color: {MUTED}; margin-bottom: 28px; }}
.uc-pull {{ font-size: 24px; line-height: 1.4; font-weight: 500; color: {INK}; border-left: 4px solid {ACCENT};
  padding: 4px 0 4px 22px; margin: 26px 0 10px; }}
.uc-pull small {{ display:block; font-size: 13px; color:{MUTED}; font-weight: 500; margin-top: 10px; }}
.uc-cue {{ display:inline-block; margin-top: 30px; font-weight: 700; color: {INK} !important; text-decoration: none !important;
  border-bottom: 2px solid {INK}; padding-bottom: 2px; }}
.uc-section {{ padding: 72px 0 8px; border-top: 1px solid {LINE}; margin-top: 64px; }}
.uc-section h2 {{ font-size: 32px; font-weight: 800; margin: 0 0 8px; }}
.uc-takeaway {{ font-size: 19px; font-weight: 600; color: {INK}; margin: 0 0 24px; line-height: 1.45; }}
.uc-find {{ display:grid; grid-template-columns: 150px 1fr; gap: 22px; padding: 26px 0; border-bottom: 1px solid {LINE}; }}
.uc-find .num {{ font-size: 48px; font-weight: 800; letter-spacing: -0.03em; color: {INK}; line-height: 1; }}
.uc-find .num small {{ display:block; font-size: 12px; font-weight: 600; color:{MUTED}; letter-spacing: 0; margin-top: 8px; line-height: 1.35; }}
.uc-find h3 {{ font-size: 22px; font-weight: 800; margin: 0 0 6px; }}
.uc-find p {{ color: {MUTED}; margin: 0 0 10px; font-size: 16px; }}
.uc-find .q {{ font-size: 16px; color: {INK}; font-style: italic; }}
.uc-sample {{ display:inline-block; font-size: 12px; font-weight: 700; color: #9A6700; background: #FFF6DB;
  border-radius: 8px; padding: 6px 10px; margin-bottom: 18px; }}
.uc-trust {{ display:grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }}
.uc-bar {{ height: 10px; background: {SOFT}; border-radius: 999px; overflow: hidden; margin: 6px 0 14px; }}
.uc-bar > div {{ height: 100%; background: {INK}; border-radius: 999px; }}
.uc-barrow {{ display:flex; justify-content: space-between; font-size: 15px; font-weight: 600; }}
.uc-foot {{ color:{MUTED}; font-size: 13px; text-align:center; padding: 60px 0 0; }}
@media (max-width: 760px) {{
  .uc-big {{ font-size: 64px; }} .uc-lead {{ font-size: 28px; }} .uc-find {{ grid-template-columns: 1fr; gap: 8px; }}
  .uc-trust {{ grid-template-columns: 1fr; }}
  .uc-kpis {{ grid-template-columns: repeat(2, minmax(0,1fr)); }}
}}
</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def topbar(pill: str = "PM case study"):
    st.markdown(f'<div class="uc-topbar"><div class="uc-brand">Urban Company <span>· Repeat Booking Discovery</span></div>'
                f'<div class="uc-pill">{html.escape(pill)}</div></div>', unsafe_allow_html=True)


def hero(title: str, sub: str):
    st.markdown(f'<div class="uc-hero"><h1>{html.escape(title)}</h1><p>{html.escape(sub)}</p></div>',
                unsafe_allow_html=True)


def kpis(items: list[tuple[str, str]]):
    cells = "".join(f'<div class="uc-kpi"><div class="v">{html.escape(v)}</div><div class="l">{html.escape(l)}</div></div>'
                    for v, l in items)
    st.markdown(f'<div class="uc-kpis">{cells}</div>', unsafe_allow_html=True)


def quote(text: str, meta: str = ""):
    st.markdown(f'<div class="uc-quote">{html.escape(text)}' + (f"<small>{html.escape(meta)}</small>" if meta else "")
                + "</div>", unsafe_allow_html=True)


def esc(s) -> str:
    return html.escape(str(s))
