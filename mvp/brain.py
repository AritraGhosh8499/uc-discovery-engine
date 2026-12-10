"""The thinking part of the Next-booking helper. No Streamlit here, so it can be tested on its own.

Two jobs:
  1. pick_step()  - a booking broke: read what the customer wrote and pick ONE next step from a fixed toolbox.
                    The AI (Groq) picks when a key is set; keyword rules pick when it is not (or the AI fails).
  2. plan_reminders() - nothing went wrong: work out the customer's usual gap and a reminder plan that never
                    sends more than 3 reminders a month.

Hard limits (from the case brief): nothing here books, messages Urban Company or a pro, touches an account,
or reads Urban Company's site. It only uses what the customer types plus the public facts in PUBLIC_FACTS.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

MAX_REMINDERS_A_MONTH = 3  # one form respondent said 3 a month is the most they'd accept

# ---------------------------------------------------------------- the toolbox: the only steps the helper can pick
TOOLS = {
    "rebook_now": "Rebook a new slot on Urban Company now",
    "fee_refund": "Ask Urban Company Help to reverse the cancellation fee",
    "redo": "Ask for a free redo of the poor work",
    "damage_claim": "Report damage with photos",
    "escalate": "Escalate a support dead end",
    "plan_next": "Plan your next booking (nothing to fix)",
}
ISSUES = {
    "cancelled": "Pro cancelled, came late or didn't show",
    "support": "Stuck with the app or support",
    "poor_work": "Work was poor or left unfinished",
    "damage": "Something was damaged or went missing",
    "fine": "It went fine",
}
URGENCY = ["today", "this week", "no rush"]

# Public facts the steps lean on. Kept short and dated so a mentor can check them.
PUBLIC_FACTS = {
    "fee": "Urban Company's public support notes say a cancellation fee can apply within 12 hours of the slot, "
           "and is refunded when the professional caused the cancellation (cancelled, refused or came late).",
    "window": "Urban Company's public support notes give a short window (3 days for home cleaning) to raise "
              "poor work, with photos.",
    "nch": "The National Consumer Helpline (call 1915 or consumerhelpline.gov.in) is the government's free "
           "route when a company's own support doesn't answer. Urban Company is listed on it.",
}
SOURCES = {
    "UC public support note (cancellation, poor service, damage)":
        "https://urbancompany.helpsite.com/articles/125832-poor-service-cancellation-damage",
    "National Consumer Helpline": "https://consumerhelpline.gov.in",
}


@dataclass
class Pick:
    issue: str
    tool: str
    also: str | None
    reason: str
    picked_by: str            # "AI (Groq ...)" or "Rules"
    note_detail: str = ""     # one line the AI pulls out for the copy-ready note
    flags: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- rules: used when no AI key, and as a safety net
KEYWORDS = {
    "damage": r"damag|broke|broken|scratch|stain(ed)? (my|the)|missing|stole|theft|crack|burn",
    "cancelled": r"cancel|no.?show|didn.?t (come|show|turn)|never (came|showed)|late|reschedul|not assigned|"
                 r"waiting for (the )?(pro|professional)",
    "support": r"support|chat ?bot|bot|help ?(centre|center|section)|no (reply|response)|refund (not|pending)|"
               r"call(ed)? (them|customer care)|ticket|stuck|app (crash|not)",
    "poor_work": r"poor|bad (job|work|service)|not clean|dirty|unfinished|half|incomplete|redo|rework|"
                 r"didn.?t (clean|finish|fix)|still (leak|not)|not (fixed|working)",
}


def rules_issue(text: str, chosen: str | None) -> str:
    t = (text or "").lower()
    for issue in ("damage", "cancelled", "support", "poor_work"):  # damage first: it is the most serious
        if re.search(KEYWORDS[issue], t):
            return issue
    return chosen or "fine"


def tool_for(issue: str, urgency: str, text: str = "") -> tuple[str, str | None, str]:
    """Map an issue to one main step and at most one extra step. Returns (tool, also, reason)."""
    t = (text or "").lower()
    if issue == "cancelled":
        if urgency == "today" or urgency == "this week":
            return ("rebook_now", "fee_refund" if re.search(r"fee|charg|deduct", t) else None,
                    "You still need the job done soon, so a new slot comes first. Sorting money can wait a day.")
        if re.search(r"fee|charg|deduct|refund", t):
            return ("fee_refund", "rebook_now", "You were charged for a cancellation you didn't cause.")
        return ("rebook_now", None, "The pro cancelled, so the fastest fix is a fresh slot with some buffer.")
    if issue == "support":
        return ("escalate", None, "Support has stopped answering, so move it one level up with a clear, dated note.")
    if issue == "poor_work":
        return ("redo", None, "Poor work is usually fixed with a free redo, but only if you raise it fast with photos.")
    if issue == "damage":
        return ("damage_claim", None, "Damage needs photos and a written claim on the booking, the same day if you can.")
    return ("plan_next", None, "Nothing to fix. The only risk is forgetting, so plan the next one.")


def rules_pick(text: str, chosen: str | None, urgency: str) -> Pick:
    issue = rules_issue(text, chosen)
    tool, also, reason = tool_for(issue, urgency, text)
    flags = []
    if chosen and chosen != issue:
        flags.append(f"You picked '{ISSUES[chosen]}', but your words read like '{ISSUES[issue]}'.")
    return Pick(issue, tool, also, reason, "Rules", flags=flags)


# ---------------------------------------------------------------- AI pick (Groq, OpenAI-compatible)
SYSTEM = f"""You help an Urban Company customer whose home-service booking just went wrong (or went fine).
Read their words and choose ONE main next step from this fixed toolbox, plus at most one extra step.
Toolbox (use the key): {json.dumps(TOOLS)}
Issue types (use the key): {json.dumps(ISSUES)}
Rules:
- Get the job done first: if the pro cancelled and they need it today or this week, main step = rebook_now.
- fee_refund only if they mention a fee, charge or deduction.
- poor work -> redo; damage, theft or missing items -> damage_claim (damage outranks everything else).
- support not replying, bot loops, refund pending for days -> escalate.
- Only pick plan_next if nothing went wrong.
- Never suggest discounts, coupons, memberships, booking for them, or contacting the pro outside the app.
- note_detail: one short factual line from their words for a complaint note (no names, phone numbers or addresses).
Reply with ONE JSON object: {{"issue": key, "tool": key, "also": key or null, "reason": "max 25 words, plain English",
"note_detail": "max 20 words"}}"""


def _groq_key() -> str:
    k = os.environ.get("GROQ_API_KEY", "").strip()
    if not k:
        try:
            import streamlit as st
            k = str(st.secrets.get("GROQ_API_KEY", "")).strip()
        except Exception:  # noqa: BLE001  no secrets file is fine
            k = ""
    return k


MODEL = os.environ.get("MVP_MODEL", "openai/gpt-oss-20b")


def ai_available() -> bool:
    return bool(_groq_key())


def ai_pick(text: str, chosen: str | None, urgency: str, service: str) -> Pick:
    from openai import OpenAI
    c = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=_groq_key(), max_retries=1, timeout=20)
    user = (f"Service: {service}\nThey ticked: {ISSUES.get(chosen or '', 'nothing')}\n"
            f"They need it done: {urgency}\nTheir words: {text or '(none)'}")
    r = c.chat.completions.create(
        model=MODEL, temperature=0, max_tokens=600, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
        extra_body={"reasoning_effort": "low"},
    )
    out = json.loads(r.choices[0].message.content)
    issue, tool, also = out.get("issue"), out.get("tool"), out.get("also")
    if issue not in ISSUES or tool not in TOOLS:
        raise ValueError(f"AI answer outside the toolbox: {out}")
    if also not in TOOLS or also == tool:
        also = None
    flags = []
    if chosen and chosen != issue:
        flags.append(f"You picked '{ISSUES[chosen]}', but your words read like '{ISSUES[issue]}'.")
    return Pick(issue, tool, also, str(out.get("reason", ""))[:220], f"AI (Groq {MODEL})",
                str(out.get("note_detail", ""))[:160], flags)


def pick_step(text: str, chosen: str | None, urgency: str, service: str) -> Pick:
    """AI first, rules as the safety net. The answer is always one of the TOOLS."""
    if (text or "").strip() and ai_available():
        try:
            return ai_pick(text, chosen, urgency, service)
        except Exception as e:  # noqa: BLE001  any AI failure falls back to rules
            p = rules_pick(text, chosen, urgency)
            p.picked_by = f"Rules (AI unavailable: {type(e).__name__})"
            return p
    return rules_pick(text, chosen, urgency)


# ---------------------------------------------------------------- what each step tells the customer
def steps_for(tool: str, service: str) -> list[str]:
    s = service.lower()
    return {
        "rebook_now": [
            "Open the cancelled booking in the Urban Company app, tap Help, and paste the note below to ask why.",
            "Tap Accept on the quick fix (a ready slot with the same service, address and price), or pick another time.",
            "If this slot also slips, rebook straight away and say it's the second time in Help.",
        ],
        "fee_refund": [
            "Open the cancelled booking in the Urban Company app and tap Help.",
            "Paste the note below. It says the pro caused the cancellation, so the fee should come back.",
            "Screenshot the cancellation message and the fee line, in case you need them later.",
        ],
        "redo": [
            "Take clear photos of what wasn't done, today.",
            "Open the booking in the Urban Company app, tap Help, and ask for a redo. Paste the note below.",
            "Raise it within 3 days. After that the window usually closes.",
        ],
        "damage_claim": [
            "Photograph the damage now, close up and from a distance, before anything is cleaned or moved.",
            "Open the booking in the Urban Company app, tap Help, and report damage. Paste the note below.",
            "Keep any bill or warranty card for the damaged item.",
        ],
        "escalate": [
            "Send the note below once more on the booking's Help chat, and save a screenshot with the date.",
            "If there's no useful reply in 48 hours, file it with the National Consumer Helpline (call 1915 or "
            "consumerhelpline.gov.in). It's free, and Urban Company is listed there.",
            "Keep the job moving meanwhile: if the service itself is still pending, rebook a new slot.",
        ],
        "plan_next": [
            "Nothing to fix. Set the reminder below so the next one is booked before you run out of time.",
        ],
    }[tool]


def note_for(tool: str, service: str, when: date | None, detail: str) -> str:
    day = when.strftime("%d %b %Y") if when else "[date]"
    d = (detail or "").strip().rstrip(".")
    extra = f" {d}." if d else ""
    return {
        "rebook_now": f"Hi, my {service.lower()} booking on {day} was cancelled.{extra} Please tell me why it was "
                      f"cancelled, and show me the next free slots today or tomorrow. Thank you.",
        "fee_refund": f"Hi, my {service.lower()} booking on {day} was cancelled by the professional, not by me, "
                      f"but I was charged a cancellation fee.{extra} Please reverse the fee. Thank you.",
        "redo": f"Hi, the {service.lower()} on {day} was not completed properly.{extra} Photos attached. "
                f"Please arrange a redo at the earliest slot. Thank you.",
        "damage_claim": f"Hi, during the {service.lower()} on {day} an item was damaged.{extra} Photos attached. "
                        f"Please register a damage claim and tell me the next step. Thank you.",
        "escalate": f"Hi, I raised an issue about my {service.lower()} booking on {day} and haven't had a "
                    f"resolution.{extra} Please escalate this and reply with a resolution date. Thank you.",
        "plan_next": "",
    }[tool]


# ---------------------------------------------------------------- first 10 minutes after a cancellation
# What the discovery engine saw in public posts about last-minute cancellations (data/subthemes.json, 37 posts).
CANCEL_PATTERNS = [("Nobody turned up, no notice", 12), ("Cancelled close to the slot", 11),
                   ("Kept happening (2+ times)", 11), ("Moved without asking", 3)]


def other_slots(slot: time, urgency: str, now: datetime) -> list[tuple[str, str]]:
    """Three windows to look for in the app, in order. Built only from the customer's own slot time and urgency;
    we can't see Urban Company's real slots, so these are where to look first, not promises."""
    def fmt(dt: datetime) -> str:
        return dt.strftime("%I:%M %p").lstrip("0")
    base = datetime.combine(now.date(), slot)
    tomorrow_morning = datetime.combine(now.date() + timedelta(days=1), time(9, 0))
    out = []
    if urgency == "today":
        start = max(now + timedelta(hours=1), base)
        start = start.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        if start.hour <= 18:
            out.append(("Later today", f"from {fmt(start)}"))
        if start.hour + 2 <= 19:
            out.append(("Later today, with buffer", f"from {fmt(start + timedelta(hours=2))}"))
        out.append(("Tomorrow, first slot", f"from {fmt(tomorrow_morning)}"))
        out.append(("Tomorrow, your usual time", f"{fmt(base)}"))
    elif urgency == "this week":
        out += [("Tomorrow, first slot", f"from {fmt(tomorrow_morning)}"),
                ("Tomorrow, your usual time", fmt(base)),
                ("Weekend morning", "Sat or Sun from 9 AM")]
    else:
        out += [("Same time next week", fmt(base)), ("A weekday morning", "from 9 AM, usually easier to fill"),
                ("Weekend morning", "Sat or Sun from 9 AM")]
    return out[:3]


# ---------------------------------------------------------------- reminder plan (nothing went wrong)
FREQ_DAYS = {"Every week": 7, "Every 2 weeks": 14, "Every month": 30, "Every 6 weeks": 42,
             "Every 2 months": 60, "Every 3 months": 90}


@dataclass
class Plan:
    gap_days: int
    gap_source: str
    next_due: date
    remind_on: date
    every_days: int          # how often the reminder repeats
    per_month: float
    batch: int               # how many bookings to make per reminder (1 = one at a time)
    explain: list[str]


def usual_gap(dates: list[date]) -> int | None:
    ds = sorted(set(dates))
    if len(ds) < 2:
        return None
    gaps = [(b - a).days for a, b in zip(ds, ds[1:]) if (b - a).days > 0]
    return round(sum(gaps) / len(gaps)) if gaps else None


def plan_reminders(last: date, gap_from_dates: int | None, freq_label: str | None, today: date) -> Plan:
    if gap_from_dates:
        gap, src = gap_from_dates, "the dates you gave"
    else:
        gap, src = FREQ_DAYS.get(freq_label or "Every month", 30), f"what you picked ({freq_label})"
    gap = max(gap, 3)
    due = last + timedelta(days=gap)
    while due < today:  # already overdue: next due is now-ish
        due += timedelta(days=gap)
    lead = 2 if gap <= 14 else 3  # book a few days ahead so a good slot is still free
    remind = max(today, due - timedelta(days=lead))
    # Over-nudging guard: never more than MAX_REMINDERS_A_MONTH. Short gaps get one reminder that books several.
    batch = 1
    every = gap
    while 30 / every > MAX_REMINDERS_A_MONTH:
        batch += 1
        every = gap * batch
    per_month = round(30 / every, 1)
    explain = [f"Your usual gap is {gap} days, from {src}.",
               f"Last booking {last:%d %b} + {gap} days = next due {due:%d %b}.",
               (f"Reminder {lead} days before, on {remind:%d %b}, so a good slot is still open."
                if remind > today else "That's due now, so the first reminder is today.")]
    if batch > 1:
        explain.append(f"A reminder every {gap} days would be {30 / gap:.0f} a month, over the cap of "
                       f"{MAX_REMINDERS_A_MONTH}. So it reminds you every {every} days to book the next {batch} "
                       f"visits in one go.")
    explain.append(f"That's about {max(1, round(per_month))} reminder(s) a month (cap {MAX_REMINDERS_A_MONTH}), "
                   "and you can delete it any time.")
    return Plan(gap, src, due, remind, every, per_month, batch, explain)


def ics(plan: Plan, service: str) -> str:
    start = plan.remind_on.strftime("%Y%m%d")
    end = (plan.remind_on + timedelta(days=1)).strftime("%Y%m%d")
    what = f"Book {service.lower()}" + (f" (next {plan.batch} visits)" if plan.batch > 1 else "")
    return "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Next booking helper//EN", "BEGIN:VEVENT",
        f"UID:nbh-{start}-{abs(hash(service)) % 10**8}@next-booking-helper",
        f"DTSTAMP:{date.today():%Y%m%d}T000000Z",
        f"DTSTART;VALUE=DATE:{start}", f"DTEND;VALUE=DATE:{end}",
        f"RRULE:FREQ=DAILY;INTERVAL={plan.every_days};COUNT=6",
        f"SUMMARY:{what} on Urban Company",
        f"DESCRIPTION:Your usual gap is {plan.gap_days} days. Book a few days ahead to get a good slot.",
        "BEGIN:VALARM", "TRIGGER:PT9H", "ACTION:DISPLAY", f"DESCRIPTION:{what}", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR", ""])


def gcal_link(plan: Plan, service: str) -> str:
    from urllib.parse import urlencode
    start = plan.remind_on.strftime("%Y%m%d")
    end = (plan.remind_on + timedelta(days=1)).strftime("%Y%m%d")
    what = f"Book {service.lower()}" + (f" (next {plan.batch} visits)" if plan.batch > 1 else "") + " on Urban Company"
    q = {"action": "TEMPLATE", "text": what, "dates": f"{start}/{end}",
         "details": f"Your usual gap is {plan.gap_days} days. Book a few days ahead to get a good slot.",
         "recur": f"RRULE:FREQ=DAILY;INTERVAL={plan.every_days};COUNT=6"}
    return "https://calendar.google.com/calendar/render?" + urlencode(q)


# ---------------------------------------------------------------- Help agent (chat after a cancellation)
AGENT_SYSTEM = f"""You are the Help assistant shown when a customer's Urban Company booking was cancelled or the work was poor.
Goal: get their job done, without starting over. Be warm and brief (max 90 words), plain English, no markdown headers.
You only know the booking details and reason given below; you cannot see slots or their account. Never say you booked, messaged or refunded anything.
Never offer discounts, coupons, memberships, or contacting the pro outside the app.
Pick ONE next step from this toolbox when you know enough (key in "tool"): {json.dumps(TOOLS)}
Rules: need it soon -> rebook_now first; mentions a fee/charge -> fee_refund (as main step if no rush, else as the 2nd
thing to do); support not replying -> escalate (National Consumer Helpline 1915 after 48h); poor work -> redo;
damage -> damage_claim. If you are unsure, ask ONE short question and set tool to null.
When you pick a step, give 2-3 numbered taps and end with a short note they can paste into UC's Help chat, inside
triple backticks. Public facts you may use: {json.dumps(PUBLIC_FACTS)}
Reply with ONE JSON object: {{"reply": "...", "tool": key or null}}"""


def _urgency_from(text: str) -> str:
    t = text.lower()
    if re.search(r"today|tonight|urgent|asap|guest|party|now|tomorrow|morning", t):
        return "today"
    if re.search(r"no rush|later|next week|whenever|any ?day", t):
        return "no rush"
    if re.search(r"this week|soon|need it done|still need", t):
        return "this week"
    return "no rush"


CANCEL_REASONS = {
    "Previous job ran over time": "Their earlier job overran, so they couldn't reach you on time. It's about scheduling, "
                                  "not you. Another pro or a later slot today usually works.",
    "Professional fell ill": "Your pro is unwell. They can't come today, so a different pro is the quickest fix.",
    "Vehicle broke down on the way": "Your pro was on the way but their vehicle broke down. A later slot or another pro "
                                     "nearby is the quickest fix.",
    "No professional free in your area": "Every pro near you got booked up. Try a less busy time, like early morning "
                                         "or tomorrow.",
    "Reason not given": "The pro didn't give a reason. You can ask Urban Company Help, and I'll write the note for you.",
}


AREAS = {
    "Home cleaning": ["Kitchen", "Bathroom", "Floors", "Windows", "Fans and lights", "Cabinets"],
    "Salon at home": ["Haircut", "Waxing", "Facial", "Threading", "Manicure", "Pedicure"],
    "AC or appliance repair": ["Still not cooling", "Noise", "Leak", "Not starting", "Same fault came back"],
    "Plumbing or electrical": ["Still leaking", "Still not working", "Left a mess", "Part not fixed"],
    "Pest control": ["Pests still seen", "Areas skipped", "Smell or residue"],
}


def agent_rules(user_texts: list[str], service: str, when: date | None, reason: str = "",
                situation: str = "cancelled") -> tuple[str, str | None]:
    text = " ".join(user_texts)
    last = (user_texts[-1] if user_texts else "").lower()
    if situation == "support":
        note = (f"Hi, my request about the {service.lower()} booking has been open for 5 days with only bot replies. "
                f"Issue: {user_texts[-1] if user_texts else 'refund pending'}. Please have a person reply with a "
                f"resolution date. Thank you.")
        steps = "\n".join(f"{i}. {x}" for i, x in enumerate([
            "Tap **Talk to a human instead** below. Your case is already written, so you won't repeat yourself.",
            "If no person replies in 48 hours, file it free with the National Consumer Helpline (1915 or "
            "consumerhelpline.gov.in). Urban Company is listed there.",
            "Keep screenshots of the bot replies and dates."], 1))
        return (f"You've waited long enough, so let's **get a person on it**.\n\n{steps}\n\nYour case note:\n```\n"
                f"{note}\n```", "escalate")
    if situation == "poor_work":
        if re.search(r"damag|broke|missing|stole|scratch|burn", last):
            tool = "damage_claim"
        elif re.search(r"support|no reply|not respond|ignored", last):
            tool = "escalate"
        else:
            tool = "redo"
        steps = "\n".join(f"{i}. {x}" for i, x in enumerate(steps_for(tool, service), 1))
        lead = {"redo": "You can get a **free redo**, and it's ready to accept below. Raise it within 3 days, with photos.",
                "damage_claim": "That's a **damage claim**, which is separate from the redo. Do it today, with photos.",
                "escalate": "Let's **escalate** it with a dated note."}[tool]
        if re.search(r"refund|money", last):
            lead = ("A free redo usually comes first. If you'd rather have money back, ask for a partial refund in the "
                    "same note, with photos.")
        return (f"{lead}\n\n{steps}\n\nPaste this in UC's Help chat:\n```\n{note_for(tool, service, when, reason.capitalize())}\n```",
                tool)
    if re.search(r"\bwhy\b|reason|what happened", last) and reason:
        out = (f"**Why:** {reason}. {CANCEL_REASONS.get(reason, '')}\n\nThe fastest fix is ready: tap **Accept** "
               f"below. Same service, address and price, so you don't fill in anything again.")
        if reason == "Reason not given":
            out += f"\n\nPaste this in UC's Help chat:\n```\n{note_for('rebook_now', service, when, '')}\n```"
        return out, "rebook_now"
    issue = rules_issue(text, "cancelled")
    tool, also, _ = tool_for(issue, _urgency_from(text), text)
    steps = "\n".join(f"{i}. {s}" for i, s in enumerate(steps_for(tool, service), 1))
    note = note_for(tool, service, when, "")
    out = f"Here's what I'd do: **{TOOLS[tool]}**.\n\n{steps}"
    if note:
        out += f"\n\nPaste this in UC's Help chat:\n```\n{note}\n```"
    if also:
        out += f"\n\nAfter that: {TOOLS[also]}."
    return out, tool


def agent_reply(history: list[dict], service: str, when: date | None, slot: str,
                reason: str = "", situation: str = "cancelled") -> tuple[str, str | None, str]:
    """history = [{"role": "user"|"assistant", "content": str}]. Returns (reply, tool or None, picked_by)."""
    users = [m["content"] for m in history if m["role"] == "user"]
    if ai_available():
        try:
            from openai import OpenAI
            c = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=_groq_key(), max_retries=1, timeout=20)
            ctx = (f"A help request about {service} has been open 5 days with only bot replies. The app has a "
                   f"'Talk to a human' button that hands their written case to a person; point to it. "
                   f"National Consumer Helpline 1915 after 48h with no reply.") if situation == "support" else (
                   f"Booking: {service} on {when:%a %d %b} at {slot}, finished but the work was poor or unfinished "
                   f"({reason}). A free redo slot is ready with an 'Accept' button; poor work must be raised within 3 "
                   f"days with photos. Today is {date.today():%a %d %b}.") if situation == "poor_work" else (
                   f"Booking: {service} on {when:%a %d %b} at {slot}, cancelled. Reason the professional gave: {reason}. "
                   f"Today is {date.today():%a %d %b}. If they ask why, explain the reason plainly first. The app has a "
                   f"'Accept' button for a ready replacement slot (same service, address, price); point to it.")
            msgs = [{"role": "system", "content": AGENT_SYSTEM + "\n" + ctx}] + history[-10:]
            r = c.chat.completions.create(model=MODEL, temperature=0.2, max_tokens=900, messages=msgs,
                                          response_format={"type": "json_object"},
                                          extra_body={"reasoning_effort": "low"})
            out = json.loads(r.choices[0].message.content)
            tool = out.get("tool") if out.get("tool") in TOOLS else None
            return str(out.get("reply", "")).strip(), tool, f"AI (Groq {MODEL})"
        except Exception as e:  # noqa: BLE001
            reply, tool = agent_rules(users, service, when, reason, situation)
            return reply, tool, f"Rules (AI unavailable: {type(e).__name__})"
    reply, tool = agent_rules(users, service, when, reason, situation)
    return reply, tool, "Rules"


def quick_fixes(reason: str, slot: time, now: datetime) -> list[dict]:
    """Ready-made replacement options shown right on the cancelled booking, best first.
    In the real app these would come from live availability; in this prototype they are sample slots."""
    def at(d: date, h: int) -> dict:
        return {"date": d, "time": f"{h % 12 or 12}:00 {'AM' if h < 12 else 'PM'}"}
    today, tmr = now.date(), now.date() + timedelta(days=1)
    soon = max(now.hour + 2, slot.hour + 2, 9)
    opts = []
    if reason == "Previous job ran over time" and soon <= 18:
        opts.append({**at(today, soon), "pro": "Same pro", "why": "Your pro can still come, just later"})
    if reason != "No professional free in your area" and soon <= 18:
        opts.append({**at(today, min(soon + (2 if opts else 0), 18)), "pro": "Another top-rated pro",
                     "why": "Fastest way to get it done today"})
    opts.append({**at(tmr, 9), "pro": "Another top-rated pro" if reason != "Previous job ran over time" else "Same pro",
                 "why": "Earliest slot tomorrow"})
    opts.append({**at(tmr, slot.hour), "pro": "Any top-rated pro", "why": "Your usual time, tomorrow"})
    seen, out = set(), []
    for o in opts:
        k = (o["date"], o["time"])
        if k not in seen:
            seen.add(k); out.append(o)
    return out[:3]
