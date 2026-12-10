"""Builds the Figma-ready design of the Next-booking helper as SVG frames.

Drag any .svg (or flow-all-screens.svg) into Figma: text stays editable, shapes stay vectors.
Run: python mvp/design/make_screens.py  -> writes mvp/design/svg/*.svg
"""
from __future__ import annotations

import os
from html import escape
from textwrap import wrap

W, H = 390, 844
INK, MUTED, LINE, SOFT, ACCENT, GREEN, RED = "#0F0F0F", "#6B6B6B", "#E8E8E8", "#F5F5F5", "#6E42E5", "#0A8A4B", "#C62828"
FONT = "Inter, Arial, sans-serif"
OUT = os.path.join(os.path.dirname(__file__), "svg")


class Screen:
    def __init__(self, title: str, sub: str = "", back: bool = True):
        self.el: list[str] = []
        self.y = 0
        self.rect(0, 0, W, H, "#FFFFFF", r=0)
        self.text(24, 30, "9:41", 14, 600)
        self.text(W - 70, 30, "●●● ▮", 12, 600)
        if title:
            x = 24
            if back:
                self.rect(20, 52, 36, 36, "#FFFFFF", r=10, stroke=LINE)
                self.text(31, 76, "←", 18, 600)
                x = 70
            self.text(x, 70, title, 18, 700)
            if sub:
                self.text(x, 88, sub, 12, 400, MUTED)
            self.line(0, 104, W, 104)
            self.y = 120
        else:
            self.y = 56

    # primitives
    def rect(self, x, y, w, h, fill, r=12, stroke=None, sw=1):
        s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        self.el.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"{s}/>')

    def line(self, x1, y1, x2, y2, c=LINE, dash=False):
        d = ' stroke-dasharray="4 4"' if dash else ""
        self.el.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{c}"{d}/>')

    def text(self, x, y, t, size=14, weight=400, color=INK, anchor="start"):
        self.el.append(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
                       f'fill="{color}" text-anchor="{anchor}">{escape(t)}</text>')

    def para(self, x, t, size=13, color=MUTED, width=None, weight=400, lh=1.45):
        chars = int((width or (W - 2 * x)) / (size * 0.52))
        for ln in wrap(t, chars):
            self.y += size * lh
            self.text(x, self.y, ln, size, weight, color)
        self.y += 4

    # components
    def heading(self, t, size=15, gap=22):
        self.y += gap
        self.text(24, self.y, t, size, 700)
        self.y += 8

    def button(self, label, primary=True, dark_bg=False, x=24, w=None):
        w = w or W - 48
        if dark_bg:
            fill, stroke, col = ("#FFFFFF", None, INK) if primary else ("#111111", "#555555", "#FFFFFF")
        else:
            fill, stroke, col = (INK, None, "#FFFFFF") if primary else ("#FFFFFF", LINE, INK)
        self.rect(x, self.y, w, 46, fill, r=12, stroke=stroke)
        self.text(x + w / 2, self.y + 28, label, 14, 600, col, "middle")
        self.y += 56

    def chips(self, items, selected=(), x0=24):
        x, row_h = x0, 34
        for it in items:
            w = len(it) * 7.4 + 26
            if x + w > W - 24:
                x = x0
                self.y += row_h + 8
            sel = it in selected
            self.rect(x, self.y, w, row_h, SOFT if sel else "#FFFFFF", r=17, stroke=INK if sel else LINE)
            self.text(x + w / 2, self.y + 22, it, 13, 600 if sel else 400, INK, "middle")
            x += w + 8
        self.y += row_h + 6

    def radios(self, items, selected=0):
        for i, it in enumerate(items):
            sel = i == selected
            self.rect(24, self.y, W - 48, 42, SOFT if sel else "#FFFFFF", r=12, stroke=INK if sel else LINE)
            self.el.append(f'<circle cx="44" cy="{self.y + 21}" r="7" fill="#FFFFFF" stroke="{INK if sel else "#BBBBBB"}"'
                           f' stroke-width="{5 if sel else 1.5}"/>')
            self.text(60, self.y + 26, it, 13, 500)
            self.y += 48

    def stars(self, n):
        for i in range(5):
            self.text(28 + i * 30, self.y + 22, "★" if i < n else "☆", 22, 400, "#F5A623" if i < n else "#BBBBBB")
        self.y += 34

    def card(self, tag, tag_color, title, lines, border=LINE, bw=1, body=None):
        top = self.y
        y = top + 16
        tw = len(tag) * 6.6 + 18
        bg = {"red": "#FDECEC", "green": "#E7F6EE", "violet": "#F1ECFF"}[tag_color]
        fg = {"red": RED, "green": GREEN, "violet": ACCENT}[tag_color]
        inner: list[str] = []
        inner.append(f'<rect x="40" y="{y}" width="{tw}" height="22" rx="11" fill="{bg}"/>')
        inner.append(f'<text x="{40 + tw / 2}" y="{y + 15}" font-family="{FONT}" font-size="11" font-weight="700" '
                     f'fill="{fg}" text-anchor="middle">{escape(tag)}</text>')
        y += 46
        inner.append(f'<text x="40" y="{y}" font-family="{FONT}" font-size="17" font-weight="700" fill="{INK}">'
                     f'{escape(title)}</text>')
        for ln in lines:
            y += 20
            inner.append(f'<text x="40" y="{y}" font-family="{FONT}" font-size="13" fill="{MUTED}">{escape(ln)}</text>')
        if body:
            y += 14
            inner.append(f'<line x1="40" y1="{y}" x2="{W - 40}" y2="{y}" stroke="{LINE}" stroke-dasharray="4 4"/>')
            for ln in wrap(body, 44):
                y += 19
                inner.append(f'<text x="40" y="{y}" font-family="{FONT}" font-size="13" fill="{MUTED}">'
                             f'{escape(ln)}</text>')
        y += 18
        self.rect(24, top, W - 48, y - top, "#FFFFFF", r=16, stroke=border, sw=bw)
        self.el.extend(inner)
        self.y = y + 12

    def notice(self, title, body, small, buttons):
        top = self.y
        h = 60 + 19 * len(wrap(body, 44)) + 20 + 56 * len(buttons)
        self.rect(24, top, W - 48, h, "#111111", r=18)
        self.text(40, top + 30, title, 15, 700, "#FFFFFF")
        self.y = top + 38
        for ln in wrap(body, 44):
            self.y += 19
            self.text(40, self.y, ln, 13, 400, "#DDDDDD")
        self.y += 20
        self.text(40, self.y, small, 11, 400, "#AAAAAA")
        self.y += 14
        for i, b in enumerate(buttons):
            self.button(b, primary=i == 0, dark_bg=True, x=40, w=W - 80)
        self.y = top + h + 14

    def note(self, t, color="#FFF6E5"):
        lines = wrap(t, 46)
        self.rect(24, self.y, W - 48, 20 + 19 * len(lines), color, r=12)
        y = self.y + 6
        for ln in lines:
            y += 19
            self.text(38, y, ln, 13, 400, INK)
        self.y += 30 + 19 * len(lines)

    def svg(self, x=0, y=0, frame_name=""):
        body = "\n".join(self.el)
        return (f'<g id="{escape(frame_name)}" transform="translate({x},{y})"><clipPath id="c-{escape(frame_name)}">'
                f'<rect width="{W}" height="{H}" rx="0"/></clipPath><g clip-path="url(#c-{escape(frame_name)})">'
                f'{body}</g></g>')


def doc(content, w, h, bg="#FFFFFF"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<rect width="{w}" height="{h}" fill="{bg}"/>{content}</svg>')


# ---------------------------------------------------------------- the screens
SERVICE, DAY, SLOT = "Home cleaning", "Thu 10 Dec", "10:00 AM"
REASON = "Previous job ran over time"
REASON_TXT = "Their earlier job overran, so they couldn't reach you on time. Another pro or a later slot today usually works."


def s_start():
    s = Screen("", back=False)
    s.text(24, 80, "PROTOTYPE · NEXT-BOOKING HELPER", 11, 700, ACCENT)
    s.text(24, 112, "Pick a situation to try", 24, 800)
    s.y = 126
    s.para(24, "Each one opens the app at the moment it happens.")
    for t, sub, prim in [("The pro cancels at the last minute", "Rebook today or another date, with the reason", True),
                         ("The job is finished but not done right", "Rate it, say what went wrong, get a free fix", False),
                         ("The job went fine", "Set a reminder for when it's due again", False)]:
        top = s.y + 8
        s.rect(24, top, W - 48, 124, "#FFFFFF", r=16, stroke=LINE)
        s.text(40, top + 30, t, 15, 700)
        s.text(40, top + 50, sub, 12, 400, MUTED)
        s.y = top + 66
        s.button("Try this", prim, x=40, w=W - 80)
        s.y = top + 132
    return s


def s_a1():
    s = Screen("My bookings", "Demo app · prototype")
    s.notice("🔔 Your professional cancelled",
             f"{SERVICE}, {DAY} · {SLOT}. Reason: {REASON}. {REASON_TXT}",
             "Pros must choose a reason before they can cancel.",
             ["Rebook immediately (today)", "Rebook for another date", "Not now"])
    s.card("Cancelled by the professional", "red", SERVICE, [f"{DAY} · {SLOT}"], body=f"Reason given by the pro: {REASON}.")
    return s


def s_a2():
    s = Screen("Rebook today", "Same service, address and price")
    s.heading(f"Slots left today, {DAY}", gap=10)
    s.chips(["1:00 PM", "2:00 PM", "3:00 PM", "4:00 PM", "5:00 PM", "6:00 PM", "7:00 PM", "8:00 PM"], {"2:00 PM"})
    s.heading("What kind of professional?")
    s.radios(["Fastest available pro", "Top-rated pro (4.8★+)", "Experienced pro (500+ jobs)", "Same pro, later today"], 0)
    s.y += 8
    s.button("Book this slot")
    return s


def s_a3():
    s = Screen("Rebook for another date", "Same service, address and price")
    s.heading("Date", gap=10)
    s.chips(["Fri 11 Dec", "Sat 12 Dec", "Sun 13 Dec", "Mon 14 Dec", "Tue 15 Dec"], {"Sat 12 Dec"})
    s.heading("Time")
    s.chips(["8:00 AM", "10:00 AM", "12:00 PM", "2:00 PM", "4:00 PM", "6:00 PM"], {"10:00 AM"})
    s.heading("What kind of professional?")
    s.radios(["Fastest available pro", "Top-rated pro (4.8★+)", "Experienced pro (500+ jobs)"], 1)
    s.y += 8
    s.button("Book this slot")
    return s


def s_confirm(when, pro, what, price, title="Confirm your booking"):
    s = Screen(title, SERVICE)
    top = s.y
    rows = [("Service", SERVICE), ("When", when), ("Professional", pro), ("What happens", what), ("Price", price)]
    s.rect(24, top, W - 48, 30 + 26 * len(rows), "#FFFFFF", r=16, stroke=LINE)
    y = top + 14
    for k, v in rows:
        y += 26
        s.text(40, y, f"{k}:", 13, 700)
        s.text(40 + len(k) * 8 + 12, y, v, 13, 400, MUTED)
    s.y = top + 46 + 26 * len(rows)
    s.para(24, "Nothing is booked until you tap Confirm.", 12)
    s.y += 6
    s.button("Change", False, w=(W - 58) / 2)
    s.y -= 56
    s.button("Confirm", True, x=24 + (W - 58) / 2 + 10, w=(W - 58) / 2)
    s.para(24, "Demo: confirming here sends nothing to Urban Company.", 12)
    return s


def s_a5():
    s = Screen("My bookings", "Demo app · prototype")
    s.card("Confirmed", "green", SERVICE, [f"Today, {DAY} · 2:00 PM · Fastest available pro"], border=GREEN, bw=1.5,
           body="Same address and price. You'll get the pro's name 1 hour before.")
    s.card("Cancelled by the professional", "red", SERVICE, [f"{DAY} · {SLOT}"], body=f"Reason given by the pro: {REASON}.")
    return s


def s_b1():
    s = Screen("My bookings", "Demo app · prototype")
    s.card("Job finished", "green", SERVICE, ["Today · 10:00 AM · Free fix window open till Sun 13 Dec"])
    s.heading("Rate the work", gap=12)
    s.stars(0)
    s.heading("Rate the professional", gap=8)
    s.stars(0)
    return s


def s_b2():
    s = Screen("My bookings", "Demo app · prototype")
    s.heading("Rate the work", gap=6)
    s.stars(2)
    s.heading("Rate the professional", gap=12)
    s.stars(3)
    s.heading("What went wrong?", gap=12)
    s.chips(["Kitchen", "Bathroom", "Floors", "Windows", "Fans and lights", "Cabinets", "Left unfinished",
             "Pro was rushed or rude", "Asked for extra money", "Something got damaged", "Other"], {"Kitchen", "Other"})
    s.heading("Tell us in your words", 13, gap=10)
    s.rect(24, s.y, W - 48, 42, SOFT, r=12, stroke=LINE)
    s.text(38, s.y + 26, "stove still greasy and they asked 200 extra", 13)
    s.y += 50
    s.para(24, "AI read your words as: work was poor or left unfinished.", 12)
    s.note("You never owe more than the price you booked. Don't pay extra on the day; tell the agent below.")
    return s


def s_b3():
    s = Screen("Get it fixed, free", "Kitchen, stove not done properly")
    s.heading("What should happen?", gap=6)
    s.radios(["Finish only what was missed", "Redo the whole job"], 0)
    s.heading("Who comes?", gap=8)
    s.radios(["An experienced pro (4.8★, 500+ jobs)", "The same pro"], 0)
    s.card("Extra charge: ₹0", "green", "Price is locked", ["No surprise charges on the day."], border=GREEN)
    s.heading("Date and time", gap=2)
    s.chips(["Today 10 Dec", "Tomorrow 11 Dec", "Sat 12 Dec"], {"Tomorrow 11 Dec"})
    s.chips(["8:00 AM", "10:00 AM", "12:00 PM", "2:00 PM"], {"10:00 AM"})
    s.button("Continue")
    s.button("Talk to a human agent", False)
    return s


def s_b5():
    s = Screen("Talk to a human", "Urban Company support · demo")
    s.heading("Your case, already written for the agent", 14, gap=6)
    lines = wrap("My home cleaning on 10 Dec wasn't done right: kitchen, stove still greasy. The pro asked for "
                 "200 extra. I'd like it fixed at no extra charge.", 44)
    s.rect(24, s.y, W - 48, 22 + 19 * len(lines), SOFT, r=12)
    y = s.y + 6
    for ln in lines:
        y += 19
        s.text(38, y, ln, 13)
    s.y += 32 + 19 * len(lines)
    s.para(24, "So you don't have to repeat yourself.", 12)
    s.heading("How do you want to talk?", 14, gap=18)
    s.radios(["Call me back in 10 minutes", "Chat with a person now"], 0)
    s.button("Connect me")
    s.note("Demo: in the real app this goes to a support agent with the summary above.", "#E7F6EE")
    return s


def s_c1():
    s = Screen("My bookings", "Demo app · prototype")
    s.card("Job finished", "green", SERVICE, ["Sun 29 Nov · 10:00 AM"])
    s.heading("Rate the work", gap=12)
    s.stars(5)
    s.heading("Rate the professional", gap=8)
    s.stars(5)
    s.y += 10
    s.button("Remind me when it's due")
    s.para(24, "Off unless you turn it on. Max 3 reminders a month.", 12)
    return s


def s_c2():
    s = Screen("Remind me when due", SERVICE)
    s.heading("How often do you need it?", 14, gap=6)
    s.chips(["Every 2 weeks", "Every month", "Every 2 months"], {"Every month"})
    s.card("Next due", "violet", "Tue 29 Dec", ["Reminder on Sat 26 Dec, then every 30 days", "Max 3 a month"])
    s.button("Add to my calendar")
    s.button("Add to Google Calendar", False)
    s.para(24, "We never read your calendar. This adds one event you can change or delete.", 12)
    return s


FLOWS = [
    ("Start", [("0 Start", s_start)]),
    ("A · Pro cancels at the last minute", [("A1 Notification + reason", s_a1), ("A2 Rebook today", s_a2),
                                            ("A3 Another date", s_a3),
                                            ("A4 Confirm", lambda: s_confirm("Today, Thu 10 Dec · 2:00 PM",
                                                                             "Fastest available pro",
                                                                             "Full service, as booked",
                                                                             "Same price as before")),
                                            ("A5 Booked", s_a5)]),
    ("B · Job finished, not done right", [("B1 Rate work and pro", s_b1), ("B2 What went wrong", s_b2),
                                          ("B3 Free fix + slot", s_b3),
                                          ("B4 Confirm", lambda: s_confirm("Fri 11 Dec · 10:00 AM", "Experienced pro",
                                                                           "Finish what was missed",
                                                                           "₹0 extra, price locked")),
                                          ("B5 Talk to a human", s_b5)]),
    ("C · Job went fine", [("C1 Rate + remind", s_c1), ("C2 Add to calendar", s_c2)]),
]
NOTES = {"A2 Rebook today": "or", "A3 Another date": "", "B5 Talk to a human": "any time"}


def main():
    os.makedirs(OUT, exist_ok=True)
    gap_x, gap_y, pad, lab = 80, 140, 60, 60
    cols = max(len(f[1]) for f in FLOWS)
    big_w = pad * 2 + cols * W + (cols - 1) * gap_x
    big_h = pad + len(FLOWS) * (H + gap_y + lab)
    parts = [f'<text x="{pad}" y="{pad - 16}" font-family="{FONT}" font-size="28" font-weight="800" fill="{INK}">'
             f'Next-booking helper · user flows</text>']
    y = pad + 30
    for flow, screens in FLOWS:
        parts.append(f'<text x="{pad}" y="{y + 30}" font-family="{FONT}" font-size="22" font-weight="700" '
                     f'fill="{ACCENT}">{escape(flow)}</text>')
        y += lab
        for i, (name, fn) in enumerate(screens):
            x = pad + i * (W + gap_x)
            sc = fn()
            with open(os.path.join(OUT, name.replace(" ", "_").replace("+", "and") + ".svg"), "w", encoding="utf-8") as f:
                f.write(doc(sc.svg(frame_name=name), W, H))
            parts.append(f'<text x="{x}" y="{y - 12}" font-family="{FONT}" font-size="15" font-weight="600" '
                         f'fill="{MUTED}">{escape(name)}</text>')
            parts.append(f'<rect x="{x - 1}" y="{y - 1}" width="{W + 2}" height="{H + 2}" rx="4" fill="none" '
                         f'stroke="#D0D0D0"/>')
            parts.append(sc.svg(x, y, name))
            if i < len(screens) - 1:
                ax = x + W + 10
                parts.append(f'<line x1="{ax}" y1="{y + H / 2}" x2="{ax + gap_x - 24}" y2="{y + H / 2}" '
                             f'stroke="{ACCENT}" stroke-width="3"/><polygon points="{ax + gap_x - 24},{y + H / 2 - 8} '
                             f'{ax + gap_x - 10},{y + H / 2} {ax + gap_x - 24},{y + H / 2 + 8}" fill="{ACCENT}"/>')
                if NOTES.get(name):
                    parts.append(f'<text x="{ax + (gap_x - 20) / 2}" y="{y + H / 2 - 14}" font-family="{FONT}" '
                                 f'font-size="13" fill="{ACCENT}" text-anchor="middle">{NOTES[name]}</text>')
        y += H + gap_y
    with open(os.path.join(OUT, "flow-all-screens.svg"), "w", encoding="utf-8") as f:
        f.write(doc("".join(parts), big_w, big_h, "#F3F3F6"))
    print("wrote", len(os.listdir(OUT)), "files to", OUT)


if __name__ == "__main__":
    main()
