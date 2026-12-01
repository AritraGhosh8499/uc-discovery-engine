"""Rebuild the posts behind each finding card in assets/run_demo.html (the FP and FTOT lists).

Every post that backs a finding is included (no cap), people who left first, so "Read the N posts" shows them all.
Run after engine.score / engine.needs:   python -m engine.demo_posts
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "assets" / "run_demo.html"
TRIG = {"routine_recurring": "Routine", "breakdown_urgent": "Something broke", "seasonal": "Seasonal", "life_event": "Life event"}
ALT = {"local_provider": "Local provider", "other_platform": "Another app", "neighbour_referral": "Neighbour's pick",
       "direct_to_same_professional": "Same pro directly", "whatsapp_society_group": "WhatsApp group"}
SVC = {"ac_appliance_repair": "AC repair", "cleaning": "Cleaning", "water_purifier": "Water purifier"}
THM = {"app_and_support_issues": "support problems", "poor_service_quality": "poor work", "upsold_or_misdiagnosed": "upsold"}
KNOWN = lambda s: ~s.fillna("unknown").astype(str).str.lower().isin(["unknown", "none", "n/a", ""])  # noqa: E731


def _items(df: pd.DataFrame, label) -> list[dict]:
    df = df.assign(lft=(df.repeat_signal == "didnt_return").astype(int)).sort_values("lft", ascending=False)
    return [{"t": re.sub(r"\s+", " ", str(r.text)).strip()[:700], "s": r.source, "l": int(r.lft), "g": label(r)}
            for r in df.itertuples()]


def build() -> tuple[dict, list]:
    S = pd.read_parquet(ROOT / "data" / "scored.parquet")
    from .label import asks_who_to_call
    wd = asks_who_to_call(S)
    nl = {}
    p = ROOT / "data" / "needs_labels.jsonl"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            d = json.loads(line)
            nl[d["id"]] = d.get("need", "none")
    names = {x["id"]: x["name"] for x in json.loads((ROOT / "data" / "unmet_needs.json").read_text(encoding="utf-8"))["needs"]}
    nd = S[S.id.map(lambda i: nl.get(i, "none")).isin(names)]
    svc = S[S.category.isin(SVC) & S.theme.isin(THM)]
    fp = {
        "0": _items(S[KNOWN(S.expectation_after)], lambda r: f"Expected: {r.expectation_after}"),
        "1": _items(S[S.trigger_timing.isin(TRIG)], lambda r: TRIG[r.trigger_timing]),
        "2": _items(S[S.alternative_used.isin(ALT)], lambda r: f"Went to: {ALT[r.alternative_used]}"),
        "3": _items(S[S.repeat_signal == "didnt_return"], lambda r: f"In their words: {r.reason_own_words}"),
        "4": _items(S[wd], lambda r: ""),
        "5": _items(S[S.repeat_signal.isin(["didnt_return", "returned"])],
                    lambda r: "Left" if r.repeat_signal == "didnt_return" else "Came back"),
        "6": _items(svc, lambda r: f"{SVC[r.category]} · {THM[r.theme]}"),
        "7": _items(nd, lambda r: f"Need: {names[nl[r.id]]}"),
        "8": _items(S[S.theme.isin(["app_and_support_issues", "last_minute_cancellations"])],
                    lambda r: "App & support" if r.theme == "app_and_support_issues" else "Cancellation"),
    }
    return fp, [len(fp[str(i)]) for i in range(9)]


def run():
    fp, tot = build()
    html = DEMO.read_text(encoding="utf-8")
    html = re.sub(r"var FP = \{.*?\};\n", lambda m: "var FP = " + json.dumps(fp, ensure_ascii=False) + ";\n", html, count=1, flags=re.S)
    html = re.sub(r"var FTOT = \[.*?\];", lambda m: "var FTOT = " + json.dumps(tot) + ";", html, count=1)
    DEMO.write_text(html, encoding="utf-8")
    print("posts per finding:", tot, f"| page size {len(html.encode('utf-8')) // 1024} KB")


if __name__ == "__main__":
    run()
