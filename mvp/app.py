"""Next-booking helper: the Part 5 MVP, shown as a screen inside a home-services app.

Scenario 1, booking cancelled: the card shows why, plus a ready replacement slot to accept in one tap (demo only).
"Help" opens an AI agent that picks ONE next step from a fixed toolbox and writes a note to paste in UC's Help chat.
Scenario 2, booking finished: "Remind me when it's due" works out the due date; the customer taps Add to calendar.
It never books, messages Urban Company or pros, touches an account, reads a calendar, or reads Urban Company's site.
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

st.markdown(f"""<style>
.bk {{ border:1px solid {LINE}; border-radius:16px; padding:14px 16px; margin:8px 0 12px; }}
.bk .st {{ display:inline-block; font-size:11px; font-weight:700; padding:3px 9px; border-radius:99px; }}
.bk .st.red {{ background:#FDECEC; color:#C62828; }} .bk .st.ok {{ background:#E7F6EE; color:{GREEN}; }}
.bk .nm {{ font-weight:700; font-size:17px; margin:8px 0 2px; }} .bk .dt {{ color:{MUTED}; font-size:13px; }}
.bk .msg {{ font-size:13px; margin-top:10px; padding-top:10px; border-top:1px dashed {LINE}; color:{MUTED}; }}
[data-testid="stChatMessage"] {{ padding:6px 0; background:transparent; }}
[data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li {{ font-size:14px; }}
div[data-testid="stSegmentedControl"] button {{ font-size:13px; }}
.st-key-back_rebook button, .st-key-back_help button, .st-key-back_remind button {{ border:0; padding:0 6px;
  min-height:32px; font-size:20px; }}
pre, pre code {{ white-space:pre-wrap !important; word-break:break-word; font-size:12.5px !important; }}
[data-testid="stForm"] {{ position:sticky; bottom:0; background:#fff; padding:8px 0 4px; z-index:4; }}
[data-testid="stHorizontalBlock"] {{ flex-wrap:nowrap !important; }}
</style>""", unsafe_allow_html=True)

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime.now(IST).replace(tzinfo=None)
S = st.session_state
S.setdefault("sid", uuid.uuid4().hex[:8])
S.setdefault("view", "home")       # home | rebook | help | remind
S.setdefault("chat", [])


def log(event: str, **data):
    """Anonymous test log for Parts 6-7: a webhook (e.g. Google Sheet) if LOG_WEBHOOK_URL is set, else a local file."""
    row = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "session": S.sid, "event": event, **data}
    try:
        url = str(st.secrets.get("LOG_WEBHOOK_URL", ""))
    except Exception:  # noqa: BLE001
        url = ""
    try:
        if url:
            import urllib.request
            urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(row).encode(), method="POST",
                                   headers={"Content-Type": "application/json"}), timeout=5)
        else:
            with open(os.path.join(os.path.dirname(__file__), "test_log.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
    except Exception:  # noqa: BLE001  logging must never break the app
        pass


def go(view: str):
    S.view = view
    log("open", view=view)


def appbar(title: str, sub: str, back: bool):
    st.markdown('<div class="status"><span>9:41</span><span>●●● ▴ ▮</span></div>', unsafe_allow_html=True)
    c1, c2 = st.columns([1.6, 8.4], vertical_alignment="center")
    if back:
        if c1.button("←", key=f"back_{S.view}"):
            S.view = "home"
            st.rerun()
    c2.markdown(f'<div class="t" style="font-weight:700;font-size:17px">{title}</div>'
                f'<div class="small">{sub}</div>', unsafe_allow_html=True)
    st.markdown(f'<div style="border-bottom:1px solid {LINE};margin:4px -18px 14px"></div>', unsafe_allow_html=True)




def slot_picker(key: str, first: dict | None = None) -> dict | None:
    """Dates then times, the customer picks. Nothing is booked here."""
    days = [NOW.date() + timedelta(days=i) for i in range(4)]
    labels = [("Today" if i == 0 else "Tomorrow" if i == 1 else d.strftime("%a")) + d.strftime(" %d %b")
              for i, d in enumerate(days)]
    dflt = labels[days.index(first["date"])] if first and first["date"] in days else labels[0]
    lab = st.pills("Date", labels, default=dflt, key=f"{key}_d") or dflt
    d = days[labels.index(lab)]
    start = max(NOW.hour + 2, 8) if d == NOW.date() else 8
    times = [f"{h % 12 or 12}:00 {'AM' if h < 12 else 'PM'}" for h in range(start, 20, 2)]
    if not times:
        st.caption("No slots left today. Pick another date.")
        return None
    tdef = first["time"] if first and first["date"] == d and first["time"] in times else times[0]
    t = st.pills("Time", times, default=tdef, key=f"{key}_t_{lab}") or tdef
    return {"date": d, "time": t}


def ask_confirm(bk: dict):
    S.pending_bk = bk
    S.back_to = S.view
    S.view = "confirm"
    log("confirm_open", kind=bk.get("kind"))
    st.rerun()

# ---------------------------------------------------------------- demo details (what the customer would have)
SERVICES = ["Home cleaning", "Salon at home", "AC or appliance repair", "Plumbing or electrical", "Pest control"]

# ================================================================ HOME: the booking screen
if S.view == "home":
    appbar("My bookings", "Prototype · not the real Urban Company app", back=False)
    scen = st.segmented_control("Try a scenario", ["Cancelled", "Support", "Poor work", "All good"],
                                default=S.get("scen_keep", "Cancelled"), label_visibility="collapsed")
    S.scen_keep = scen or "Cancelled"
    with st.expander("Change demo booking"):
        S.service = st.selectbox("Service", SERVICES, index=SERVICES.index(S.get("service", "Home cleaning")))
        S.when = st.date_input("Date", value=S.get("when", NOW.date()), format="DD/MM/YYYY")
        S.slot = st.time_input("Time", value=S.get("slot", datetime.strptime("10:00", "%H:%M").time()), step=1800)
        rs = list(brain.CANCEL_REASONS)
        S.reason = st.selectbox("Why the pro cancelled", rs, index=rs.index(S.get("reason", rs[0])))
    S.setdefault("reason", list(brain.CANCEL_REASONS)[0])
    S.setdefault("service", "Home cleaning"); S.setdefault("when", NOW.date())
    S.setdefault("slot", datetime.strptime("10:00", "%H:%M").time())
    slot_txt = S.slot.strftime("%I:%M %p").lstrip("0")
    S.setdefault("done_by", {})
    if S.done_by.get(S.scen_keep):
        nb = S.done_by[S.scen_keep]
        st.markdown(f'<div class="bk" style="border-color:{GREEN}"><span class="st ok">Confirmed · demo</span>'
                    f'<div class="nm">{S.service}</div><div class="dt">{nb["day"]} · {nb["time"]} · {nb["pro"]}</div>'
                    f'<div class="msg">Demo only: nothing was sent to Urban Company.</div></div>',
                    unsafe_allow_html=True)
    if scen == "Poor work":
        done = NOW.date() - timedelta(days=1)
        S.pw_when = done
        st.markdown(f'<div class="bk"><span class="st ok">Completed</span><div class="nm">{S.service}</div>'
                    f'<div class="dt">{done:%a, %d %b} · {slot_txt} · You rated it ★★☆☆☆</div>'
                    f'<div class="msg"><b style="color:{INK}">Something not right?</b> You can get a free redo until '
                    f'{done + timedelta(days=3):%a %d %b}.</div></div>', unsafe_allow_html=True)
        areas = st.pills("What wasn't done right?", brain.AREAS.get(S.service, ["Part of the job"]),
                         selection_mode="multi", key=f"areas_{S.service}")
        st.file_uploader("Add photos (optional, they stay on your phone in this demo)", type=["jpg", "jpeg", "png"],
                         accept_multiple_files=True, key="photos")
        if areas and not S.done_by.get("Poor work"):
            S.pw_reason = ", ".join(areas) + " not done properly"
            fix = st.radio("What should happen?", ["Finish only the parts that were missed", "Redo the whole job"],
                           key="pw_fix")
            pro = st.radio("Who comes?", ["An experienced pro (4.8★, 500+ jobs)", "The same pro"], key="pw_pro")
            st.markdown(f'<div class="bk" style="border:1.5px solid {GREEN}"><span class="st ok">Extra charge: ₹0</span>'
                        f'<div class="dt" style="margin-top:6px">Price is locked. No surprise charges on the day. '
                        f'If the pro asks for more, don\'t pay; tap Help.</div></div>', unsafe_allow_html=True)
            st.markdown("**Pick a time for the visit**")
            pick = slot_picker("pw", {"date": NOW.date() + timedelta(days=1), "time": "10:00 AM"})
            if pick and st.button("Continue", type="primary", use_container_width=True, key="pw_go"):
                ask_confirm({**pick, "kind": "redo", "pro": pro.split(" (")[0],
                             "what": fix, "price": "₹0 extra, price locked"})
        if st.button("Talk to Help", use_container_width=True, key="help_pw"):
            S.situation = "poor_work"; S.chat = []
            if not areas:
                S.pw_reason = "work not done properly"
            go("help"); st.rerun()
    elif scen == "Support":
        S.situation = "support"
        st.markdown(f'<div class="bk"><span class="st red">Help request open · 5 days</span>'
                    f'<div class="nm">Refund for {S.service.lower()}</div>'
                    f'<div class="dt">{S.when - timedelta(days=5):%a, %d %b} · 3 bot replies, no answer</div>'
                    f'<div class="msg">Most asked in public posts: let me reach a human by call or chat.</div></div>',
                    unsafe_allow_html=True)
        if st.button("Talk to a human", type="primary", use_container_width=True, key="sup_h"):
            go("human"); st.rerun()
        if st.button("Ask the assistant first", use_container_width=True, key="sup_a"):
            S.chat = []; go("help"); st.rerun()
    elif scen != "All good":
        S.situation = "cancelled"
        st.markdown(f'<div class="bk"><span class="st red">Cancelled</span><div class="nm">{S.service}</div>'
                    f'<div class="dt">{S.when:%a, %d %b} · {slot_txt}</div>'
                    f'<div class="msg"><b style="color:{INK}">Why:</b> {S.reason}. {brain.CANCEL_REASONS[S.reason]}'
                    f'</div></div>', unsafe_allow_html=True)
        if not S.done_by.get("Cancelled"):
            best = brain.quick_fixes(S.reason, S.slot, NOW)[0]
            bday = "Today" if best["date"] == NOW.date() else "Tomorrow"
            st.markdown(f'<div class="bk" style="border:1.5px solid {INK}"><span class="st ok">Fastest new slot</span>'
                        f'<div class="nm">{bday}, {best["time"]}</div><div class="dt">{best["pro"]} · {best["why"]}'
                        f'</div><div class="msg">Same service, address and price. Picked for you below; change it if '
                        f'you like.</div></div>', unsafe_allow_html=True)
            st.markdown("**Choose a new slot**")
            pick = slot_picker("cx", best)
            pro = st.radio("Professional", [best["pro"], "Any top-rated pro"] if best["pro"] != "Any top-rated pro"
                           else ["Any top-rated pro", "Same pro, if free"], key="cx_pro")
            if pick and st.button("Continue", type="primary", use_container_width=True, key="cx_go"):
                ask_confirm({**pick, "kind": "rebook", "pro": pro, "price": "Same price as before"})
        if st.button("Talk to Help", use_container_width=True):
            S.situation = "cancelled"; S.chat = []
            go("help"); st.rerun()
    else:
        done = S.when - timedelta(days=7) if S.when >= NOW.date() else S.when
        S.done = done
        st.markdown(f'<div class="bk"><span class="st ok">Completed</span><div class="nm">{S.service}</div>'
                    f'<div class="dt">{done:%a, %d %b} · {slot_txt}</div></div>', unsafe_allow_html=True)
        a, b = st.columns(2)
        if a.button("Book again", type="primary", use_container_width=True):
            go("rebook"); st.rerun()
        if b.button("Remind me when due", use_container_width=True):
            go("remind"); st.rerun()
    st.markdown('<div class="small" style="margin-top:18px">This prototype never books, never messages Urban '
                'Company or a professional, and never touches your account. Not built or endorsed by Urban '
                'Company.</div>', unsafe_allow_html=True)

# ================================================================ NEW BOOKING: where to look (nothing is booked)
elif S.view == "rebook":
    appbar("Make a new booking", "Same service, address and price", back=True)
    st.markdown(f'<div class="bk"><div class="nm">{S.service}</div><div class="dt">Your saved address · same price '
                f'as before</div></div>', unsafe_allow_html=True)
    days = {"Today": NOW.date(), "Tomorrow": NOW.date() + timedelta(days=1),
            (NOW.date() + timedelta(days=2)).strftime("%a %d"): NOW.date() + timedelta(days=2)}
    day = st.segmented_control("Day", list(days), default="Today", key="bk_day")
    d = days.get(day or "Today")
    start = max(NOW.hour + 2, 8) if d == NOW.date() else 8
    times = [f"{h % 12 or 12}:00 {'AM' if h < 12 else 'PM'}" for h in range(start, 20, 2)]
    if not times:
        st.caption("No more slots today. Try tomorrow.")
    else:
        t = st.segmented_control("Time", times, default=times[0], key=f"bk_t_{day}")
        pro = st.radio("Professional", ["Any top-rated pro (fastest)", "Same pro, if free"], key="bk_pro")
        if st.button("Confirm booking", type="primary", use_container_width=True):
            S.setdefault("done_by", {})["Cancelled"] = {"day": d.strftime("%a, %d %b"), "time": t or times[0],
                                                       "pro": pro.split(" (")[0]}
            log("rebook_demo", day=day, time=t, pro=pro)
            S.view = "home"
            st.rerun()
    st.caption("Demo booking: nothing is sent to Urban Company. In the real app this would be a normal booking.")

# ================================================================ CONFIRM: nothing is booked without this
elif S.view == "confirm":
    bk = S.pending_bk
    appbar("Confirm your booking", S.service, back=True)
    when_txt = f"{bk['date']:%a, %d %b} · {bk['time']}"
    rows = [("Service", S.service), ("When", when_txt), ("Professional", bk["pro"]),
            ("What happens", bk.get("what", "Full service, as booked before")), ("Price", bk["price"])]
    st.markdown('<div class="bk">' + "".join(f'<div class="dt" style="margin:6px 0"><b style="color:{INK}">{k}:</b> '
                f'{v}</div>' for k, v in rows) + '</div>', unsafe_allow_html=True)
    st.caption("Nothing is booked until you tap Confirm.")
    a, b = st.columns(2)
    if a.button("Change", use_container_width=True):
        S.view = S.get("back_to", "home"); st.rerun()
    if b.button("Confirm", type="primary", use_container_width=True):
        S.setdefault("done_by", {})["Poor work" if bk["kind"] == "redo" else "Cancelled"] = {
                   "day": bk["date"].strftime("%a, %d %b"), "time": bk["time"],
                   "pro": ("Redo · " if bk["kind"] == "redo" else "") + bk["pro"]}
        log("confirmed", kind=bk["kind"], date=str(bk["date"]), time=bk["time"], pro=bk["pro"])
        S.view = "home"; st.rerun()
    st.caption("Demo: confirming here sends nothing to Urban Company.")

# ================================================================ HUMAN: hand-off to a person (demo)
elif S.view == "human":
    appbar("Talk to a human", "Urban Company support · demo", back=True)
    sit = S.get("situation", "support")
    summary = {"support": f"Refund for my {S.service.lower()} booking has been pending for 5 days. 3 bot replies, "
                          f"no resolution. Please confirm the refund date.",
               "cancelled": f"My {S.service.lower()} on {S.when:%d %b} was cancelled ({S.reason.lower()}). "
                            f"I need it done soon.",
               "poor_work": f"My {S.service.lower()} wasn't done right: {S.get('pw_reason', 'work not done properly')}. "
                            f"I'd like it fixed at no extra charge."}.get(sit, "")
    st.markdown("**Your case, already written for the agent**")
    st.code(summary, language=None, wrap_lines=True)
    st.caption("So you don't have to repeat yourself.")
    how = st.radio("How do you want to talk?", ["Call me back in 10 minutes", "Chat with a person now"], key="h_how")
    if st.button("Connect me", type="primary", use_container_width=True):
        S.human_done = how
        log("human", how=how, situation=sit)
    if S.get("human_done"):
        st.success(f"Demo: in the real app, this request ({S.human_done.lower()}) would go to a support agent "
                   f"with the summary above. This prototype doesn't contact Urban Company.")

# ================================================================ HELP: the AI agent
elif S.view == "help":
    appbar("Help", "Assistant · " + ("AI" if brain.ai_available() else "rules mode"), back=True)
    sit = S.get("situation", "cancelled")
    if not S.chat:
        S.chat = [{"role": "assistant", "content":
                   f"Sorry your {S.service.lower()} got cancelled. I can tell you why and help you get it done "
                   "today. What do you need most right now?" if sit == "cancelled" else
                   "Sorry you're stuck. I'll get this to the right place, or connect you to a person. What's "
                   "the problem?" if sit == "support" else
                   f"Sorry your {S.service.lower()} wasn't done right. You can still get it fixed for free. "
                   "What do you need most right now?"}]
    for m in S.chat:
        with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "✨"):
            st.markdown(m["content"])
    if len(S.chat) == 1:
        quick = (["Why was it cancelled?", "I still need it done soon", "I was charged a fee", "Support isn't replying"]
                 if sit == "cancelled" else
                 ["Where is my refund?", "Bot keeps closing my ticket", "I was charged extra", "No one replies"]
                 if sit == "support" else
                 ["What can I get?", "I want a refund", "Something got damaged", "Support isn't replying"])
        cols = st.columns(2)
        for i, q in enumerate(quick):
            if cols[i % 2].button(q, key=f"q{i}", use_container_width=True):
                S.pending = q
    with st.form("ask", clear_on_submit=True, border=False):
        c1, c2 = st.columns([5, 1], vertical_alignment="bottom")
        typed = c1.text_input("Message", placeholder="Type what happened...", label_visibility="collapsed")
        sent = c2.form_submit_button("➤", use_container_width=True)
    msg = (typed.strip() if sent and typed.strip() else None) or S.pop("pending", None)
    if msg:
        S.chat.append({"role": "user", "content": msg})
        with st.spinner("Thinking..."):
            t0 = time.time()
            reply, tool, by = brain.agent_reply(S.chat, S.service, S.get("pw_when", S.when) if sit == "poor_work" else S.when,
                                                S.slot.strftime("%H:%M"),
                                                S.get("pw_reason", "") if sit == "poor_work" else S.reason, sit)
        S.chat.append({"role": "assistant", "content": reply})
        if tool:
            S.last_tool = tool
        log("agent", turn=len(S.chat) // 2, words=len(msg.split()), tool=tool, by=by,
            ms=int((time.time() - t0) * 1000))
        st.rerun()
    if len(S.chat) > 1 and sit in ("cancelled", "poor_work") and \
            not S.get("done_by", {}).get("Cancelled" if sit == "cancelled" else "Poor work"):
        if st.button("Pick a new slot" if sit == "cancelled" else "Set up the free fix", type="primary",
                     use_container_width=True):
            S.view = "home"; st.rerun()
    if st.button("Talk to a human instead", use_container_width=True, key="to_human"):
        S.view = "human"; st.rerun()
    if S.get("last_tool") and not S.get(f"rated_{len(S.chat)}"):
        st.caption("Was this the right next step?")
        a, b = st.columns(2)
        if a.button("👍 Yes", use_container_width=True):
            S[f"rated_{len(S.chat)}"] = True; log("rate", tool=S.last_tool, right=True); st.rerun()
        if b.button("👎 No", use_container_width=True):
            S[f"rated_{len(S.chat)}"] = True; log("rate", tool=S.last_tool, right=False); st.rerun()

# ================================================================ REMIND: opt-in, the customer taps
elif S.view == "remind":
    appbar("Remind me when due", S.service, back=True)
    freq = st.select_slider("How often do you need it?", list(brain.FREQ_DAYS), value="Every month")
    plan = brain.plan_reminders(S.get("done", NOW.date()), None, freq, NOW.date())
    st.markdown(f'<div class="bk"><div class="nm">Next due {plan.next_due:%a, %d %b}</div>'
                f'<div class="dt">Reminder on {plan.remind_on:%a, %d %b}, then every {plan.every_days} days · '
                f'max {brain.MAX_REMINDERS_A_MONTH} a month</div></div>', unsafe_allow_html=True)
    if st.download_button("Add to my calendar", brain.ics(plan, S.service), file_name="next-booking.ics",
                          mime="text/calendar", type="primary", use_container_width=True):
        log("reminder_saved", kind="ics", gap=plan.gap_days)
    st.link_button("Add to Google Calendar", brain.gcal_link(plan, S.service), use_container_width=True)
    st.caption("We never read your calendar. This adds one event you can change or delete.")
