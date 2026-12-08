"""Next-booking helper: the Part 5 MVP.

A: a booking broke -> the AI picks ONE next step from a fixed toolbox, with click steps and a note to copy.
B: nothing went wrong -> works out the usual gap and gives a calendar reminder (max 3 a month).
It never books, messages Urban Company or pros, touches an account, or reads Urban Company's site.
Run: streamlit run mvp/app.py
"""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from datetime import date, datetime, timedelta, timezone

import streamlit as st

sys.path.insert(0, os.path.dirname(__file__))
import brain  # noqa: E402

st.set_page_config(page_title="Next-booking helper", page_icon="🏠", layout="centered")

INK, MUTED, LINE, SOFT = "#0F0F0F", "#6B6B6B", "#E8E8E8", "#F5F5F5"
ACCENT, GREEN, BLUE = "#6E42E5", "#0A8A4B", "#6E42E5"   # clean black-and-white with a violet accent
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, p, li, label, button, input, textarea, h1, h2, h3, div {{ font-family:'Inter',system-ui,sans-serif !important; }}
.stApp {{ background:#E9E9EE; color:{INK}; }}
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"], .stDeployButton,
[data-testid="stDecoration"], [data-testid="stStatusWidget"] {{ display:none !important; }}
/* the phone */
.block-container {{ max-width:400px !important; padding:0 18px 28px !important; margin:28px auto 40px;
  background:#fff; border:11px solid #111; border-radius:46px; min-height:820px;
  box-shadow:0 30px 60px rgba(0,0,0,.18); height:820px; overflow-y:auto; scrollbar-width:none; }}
.block-container::-webkit-scrollbar {{ display:none; }}
@media (max-width:640px) {{ .block-container {{ border:0; border-radius:0; margin:0; box-shadow:none; max-width:100% !important;
  height:auto; overflow:visible; }}
  .status {{ display:none !important; }} }}
.status {{ position:sticky; top:0; z-index:6; background:#fff; margin:0 -18px; padding-left:26px !important; padding-right:26px !important; display:flex; justify-content:space-between; font-size:13px; font-weight:600; padding:12px 8px 6px; }}
.notch {{ width:110px; height:24px; background:#111; border-radius:0 0 16px 16px; margin:-12px auto 0; }}
.appbar {{ display:flex; align-items:center; gap:12px; padding:10px 0 12px; border-bottom:1px solid {LINE}; margin:0 -18px 16px;
  padding-left:18px; padding-right:18px; position:sticky; top:34px; background:#fff; z-index:5; }}
.appbar .back {{ font-size:22px; line-height:1; }}
.appbar .t {{ font-weight:700; font-size:17px; }}
.appbar .s {{ font-size:12px; color:{MUTED}; }}
.appbar .badge {{ margin-left:auto; font-size:10px; font-weight:700; letter-spacing:.08em; text-transform:uppercase;
  color:{ACCENT}; background:#F1ECFF; padding:4px 8px; border-radius:99px; }}
h1,h2,h3 {{ color:{INK}; letter-spacing:-.01em; font-weight:700 !important; }}
.eyebrow {{ font-size:11px; font-weight:700; letter-spacing:.12em; text-transform:uppercase; color:{ACCENT}; }}
.lead {{ font-size:24px; line-height:1.2; font-weight:800; margin:6px 0 8px; }}
.sub {{ font-size:14px; color:{MUTED}; line-height:1.5; margin-bottom:6px; }}
.card {{ background:#fff; border:1px solid {LINE}; border-radius:16px; padding:14px 16px; margin:12px 0;
  box-shadow:0 2px 10px rgba(0,0,0,.05); }}
.card.main {{ border:1.5px solid {INK}; }}
.card.green {{ border-left:4px solid {GREEN}; }}
.card.blue {{ background:#F7F4FF; border-color:#E3DAFF; }}
.card h3 {{ margin:2px 0 6px; font-size:18px; line-height:1.3; }}
.slots {{ display:flex; gap:8px; overflow-x:auto; margin:6px 0 8px; }}
.slot {{ flex:0 0 112px; background:#fff; border:1px solid {LINE}; border-radius:12px; padding:8px 10px; font-size:12px; }}
.why {{ color:{MUTED}; font-size:13px; line-height:1.45; margin-bottom:6px; }}
.tag {{ display:inline-block; font-size:11px; font-weight:600; padding:3px 9px; border-radius:99px;
  background:{SOFT}; color:{MUTED}; margin:0 4px 4px 0; }}
.flag {{ background:#FFF6E5; border-radius:10px; padding:8px 12px; font-size:13px; margin:8px 0; }}
.small {{ font-size:12px; color:{MUTED}; line-height:1.5; }}
.math li {{ margin-bottom:3px; font-size:13px; }}
[data-testid="stMarkdownContainer"] p {{ font-size:14px; }}
/* inputs and tappable rows */
div[role="radiogroup"] {{ gap:6px; }}
[data-testid="stRadioGroup"][aria-orientation="vertical"] label[data-testid="stRadioOption"] {{ border:1px solid {LINE}; border-radius:12px; padding:9px 12px; margin:0 !important;
  background:#fff; width:100%; margin-bottom:6px !important; }}
[data-testid="stRadioGroup"][aria-orientation="vertical"] label[data-testid="stRadioOption"]:has(input:checked) {{ border-color:{INK}; background:{SOFT}; }}
.stTextArea textarea, .stDateInput input, .stTimeInput input, div[data-baseweb="select"] > div {{ border-radius:12px !important; }}
.stButton>button, .stDownloadButton>button, .stLinkButton>a {{ border-radius:12px; font-weight:600; min-height:46px; }}
.stButton>button[kind="primary"] {{ background:{INK}; border-color:{INK}; }}
hr {{ margin:14px 0 !important; }}
[data-testid="stRadioGroup"][aria-orientation="vertical"] > div {{ width:100%; }}
</style>""", unsafe_allow_html=True)

st.markdown('<div class="status"><span>9:41</span><span>●●● ▴ ▮</span></div>'
            '<div class="appbar"><span class="back">‹</span><div><div class="t">Next-booking helper</div>'
            '<div class="s">For home-service customers</div></div><span class="badge">Prototype</span></div>',
            unsafe_allow_html=True)
st.markdown('<div class="eyebrow">Get the job done, without starting over</div>'
            '<div class="lead">What happened with your last home service?</div>'
            '<div class="sub">You get <b>one</b> next step, 3 taps to follow and a note to copy. '
            'If it all went fine, you see when it\'s due again.</div>',
            unsafe_allow_html=True)
st.markdown('<div class="small">Never books, never messages Urban Company or a pro, never logs into your '
            'account.</div>', unsafe_allow_html=True)

if "sid" not in st.session_state:
    st.session_state.sid = uuid.uuid4().hex[:8]


def log(event: str, **data):
    """Anonymous test log for Parts 6 and 7. Goes to a webhook (e.g. a Google Sheet) if one is set; else local file."""
    row = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "session": st.session_state.sid,
           "event": event, **data}
    url = ""
    try:
        url = str(st.secrets.get("LOG_WEBHOOK_URL", ""))
    except Exception:  # noqa: BLE001
        pass
    try:
        if url:
            import urllib.request
            req = urllib.request.Request(url, data=json.dumps(row).encode(), method="POST",
                                         headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=5)
        else:
            with open(os.path.join(os.path.dirname(__file__), "test_log.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
    except Exception:  # noqa: BLE001  logging must never break the tool
        pass


st.write("")
service = st.selectbox("Service", ["Home cleaning", "Salon at home", "AC or appliance repair",
                                   "Plumbing or electrical", "Pest control", "Other"])
city = st.selectbox("City", ["Delhi NCR", "Mumbai", "Bengaluru", "Hyderabad", "Chennai", "Pune", "Kolkata",
                             "Ahmedabad", "Other"])
chosen = st.radio("Which is closest?", list(brain.ISSUES), format_func=brain.ISSUES.get, index=None,
                  horizontal=False)

if chosen and chosen != "fine":
    # ---------------------------------------------------------------- Path A: the booking broke
    text = st.text_area("Tell it in your words", height=110,
                        placeholder="e.g. Pro cancelled 1 hour before. Guests are coming tomorrow and they still "
                                    "charged me a fee.")
    when = st.date_input("Booking date", value=date.today(), max_value=date.today() + timedelta(days=30),
                         format="DD/MM/YYYY")
    urgency = st.radio("Still need it done", brain.URGENCY, horizontal=True)
    slot = st.time_input("Booked time", value=datetime.strptime("10:00", "%H:%M").time(), step=1800) \
        if chosen == "cancelled" else None
    if st.button("Get my next step", type="primary", use_container_width=True):
        with st.spinner("Reading what happened..."):
            t0 = time.time()
            pick = brain.pick_step(text, chosen, urgency, service)
            ms = int((time.time() - t0) * 1000)
        st.session_state.pick = pick
        st.session_state.pick_ctx = (service, when, slot, urgency)
        st.session_state.rated = False
        log("pick", service=service, city=city, chosen=chosen, urgency=urgency, words=len((text or "").split()),
            issue=pick.issue, tool=pick.tool, also=pick.also, by=pick.picked_by, ms=ms)

    pick = st.session_state.get("pick")
    if pick and st.session_state.get("pick_ctx", (None,))[0] == service:
        svc, when, slot, urg = st.session_state.pick_ctx
        for f in pick.flags:
            st.markdown(f'<div class="flag">{f} I went with your words.</div>', unsafe_allow_html=True)
        if pick.issue == "cancelled":
            # Form (8 Dec): in the first 10 minutes people want to know why, and see other slots.
            now = datetime.now(timezone(timedelta(hours=5, minutes=30))).replace(tzinfo=None)
            slots = brain.other_slots(slot or datetime.strptime("10:00", "%H:%M").time(), urg, now)
            chips = "".join(f'<div class="slot"><b>{a}</b><br>{b}</div>' for a, b in slots)
            pats = " · ".join(f"{a} ({n})" for a, n in brain.CANCEL_PATTERNS)
            st.markdown(f'<div class="card blue"><div class="eyebrow">First 10 minutes</div>'
                        f'<h3>Why it was cancelled</h3><div class="why">Only Urban Company can see the reason. '
                        f'Ask in Help with the note below. In 37 public posts the patterns were: {pats}.</div>'
                        f'<h3>Other slots to look for, in order</h3><div class="slots">{chips}</div>'
                        f'<div class="small">We can\'t see Urban Company\'s real slots, so these are where to look '
                        f'first in the app, based on your time.</div></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="card main"><span class="tag">{brain.ISSUES[pick.issue]}</span>'
                    f'<span class="tag">Picked by {pick.picked_by}</span>'
                    f'<h3>{brain.TOOLS[pick.tool]}</h3><div class="why">{pick.reason}</div></div>',
                    unsafe_allow_html=True)
        for i, s in enumerate(brain.steps_for(pick.tool, svc), 1):
            st.markdown(f"**{i}.** {s}")
        note = brain.note_for(pick.tool, svc, when, pick.note_detail)
        if note:
            st.caption("Note to paste in the Help chat (edit freely):")
            st.code(note, language=None, wrap_lines=True)
        if pick.also:
            with st.expander(f"Also: {brain.TOOLS[pick.also]}"):
                for i, s in enumerate(brain.steps_for(pick.also, svc), 1):
                    st.markdown(f"**{i}.** {s}")
                n2 = brain.note_for(pick.also, svc, when, pick.note_detail)
                if n2:
                    st.code(n2, language=None, wrap_lines=True)
        st.link_button("Open Urban Company", "https://www.urbancompany.com", use_container_width=True)

        st.markdown("---")
        st.markdown("**Was this the right next step for you?**")
        if not st.session_state.get("rated"):
            a = b = st
            if a.button("Yes, that's what I'd do", use_container_width=True):
                st.session_state.rated = True
                log("rate", tool=pick.tool, right=True)
                st.rerun()
            better = b.selectbox("No, I'd rather...", ["—"] + [k for k in brain.TOOLS if k != pick.tool],
                                 format_func=lambda k: brain.TOOLS.get(k, k), label_visibility="collapsed")
            if better != "—":
                st.session_state.rated = True
                log("rate", tool=pick.tool, right=False, better=better)
                st.rerun()
        else:
            st.success("Thanks. This tells us how often the helper picks the right step.")

        with st.expander("Where these steps come from"):
            for v in brain.PUBLIC_FACTS.values():
                st.markdown(f"- {v}")
            for k, v in brain.SOURCES.items():
                st.markdown(f"- [{k}]({v})")
            st.markdown("- Policies can change. Checked 6 Dec 2026.")

elif chosen == "fine":
    # ---------------------------------------------------------------- Path B: nothing went wrong
    st.markdown('<div class="sub">Good. The only thing that usually goes wrong now is forgetting, or a local '
                'option being easier on the day. Let\'s set the next one up.</div>', unsafe_allow_html=True)
    last = st.date_input("Last booking", value=date.today() - timedelta(days=7), max_value=date.today(),
                         format="DD/MM/YYYY")
    how = st.radio("How should I work out your usual gap?", ["I'll pick how often", "From my past booking dates"],
                   horizontal=True)
    gap_dates, freq = None, None
    if how == "From my past booking dates":
        cols = [st, st]
        d2 = cols[0].date_input("Booking before that", value=last - timedelta(days=30), max_value=last,
                                format="DD/MM/YYYY")
        d3 = cols[1].date_input("And before that (optional)", value=None, max_value=d2, format="DD/MM/YYYY")
        gap_dates = brain.usual_gap([x for x in (last, d2, d3) if x])
    else:
        freq = st.select_slider("How often do you need it?", list(brain.FREQ_DAYS), value="Every month")

    if st.button("Plan my next booking", type="primary", use_container_width=True):
        plan = brain.plan_reminders(last, gap_dates, freq, date.today())
        st.session_state.plan = (plan, service)
        log("plan", service=service, city=city, gap=plan.gap_days, src=plan.gap_source, per_month=plan.per_month,
            batch=plan.batch)

    if st.session_state.get("plan") and st.session_state.plan[1] == service:
        plan, svc = st.session_state.plan
        st.markdown(f'<div class="card green"><span class="tag">Nothing to fix</span>'
                    f'<span class="tag">Max {brain.MAX_REMINDERS_A_MONTH} reminders a month</span>'
                    f'<h3>Next {svc.lower()} due {plan.next_due:%a %d %b}</h3>'
                    f'<div class="why">If you want a reminder, it comes on {plan.remind_on:%a %d %b}, then every '
                    f'{plan.every_days} days. Reminders are off unless you turn them on.</div></div>',
                    unsafe_allow_html=True)
        st.markdown('<ul class="math">' + "".join(f"<li>{e}</li>" for e in plan.explain) + "</ul>",
                    unsafe_allow_html=True)
        on = st.toggle("Remind me before it's due", value=False,
                       help="Off by default. Turn on only if you want a reminder.")
        if not on:
            st.caption("No reminder set. Your due date is above if you want to note it yourself.")
        else:
            if not st.session_state.get("logged_on"):
                st.session_state.logged_on = True
                log("reminder_on", per_month=plan.per_month)
            a = b = st
            if a.download_button("Add to my calendar (.ics)", brain.ics(plan, svc), file_name="next-booking.ics",
                                 mime="text/calendar", use_container_width=True):
                log("reminder_saved", kind="ics", per_month=plan.per_month)
            b.link_button("Add to Google Calendar", brain.gcal_link(plan, svc), use_container_width=True)
            st.caption("We never read your calendar. These buttons add one event that you can change or delete. "
                       "Booking stays with you, in the Urban Company app.")

st.markdown("---")
st.markdown('<div class="small">Prototype for a product case study. Not built or endorsed by Urban Company. '
            'No personal details are stored; anonymous clicks are counted to test the idea. '
            f'{"AI step-picker is on." if brain.ai_available() else "AI is off, so simple rules pick the step."}'
            '</div>', unsafe_allow_html=True)
