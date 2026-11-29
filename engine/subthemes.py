"""Step 5b: sub-reasons inside each ranked theme.

A theme like "Trust broken" is good for ranking but too broad to act on, so each post in the
top themes gets one sub-reason from a short fixed list (below). The AI picks; code counts.

  python -m engine.subthemes      -> data/subtheme_labels.jsonl (cache), data/subthemes.json (summary)

Needs the LLM (GROQ_API_KEY). Safe to re-run: cached posts are skipped, the daily limit stops cleanly.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import llm

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data"
CACHE = D / "subtheme_labels.jsonl"
BATCH = 10

# id -> (plain name, what counts). "other" catches anything that doesn't fit.
SUBS: dict[str, dict[str, tuple[str, str]]] = {
    "trust_broken": {
        "upsold_or_misdiagnosed": ("Upsold or misdiagnosed", "pro lied about the fault or parts, pushed an unneeded part, refill or new unit, or overcharged by deception"),
        "damaged_property": ("Damaged my home or appliance", "pro damaged the appliance, furniture or home, and it was not made good"),
        "theft_safety_harassment": ("Theft, safety or harassment", "items stolen, injury, threats, harassment, feeling unsafe"),
        "warranty_or_refund_refused": ("Warranty or refund refused", "repair failed and the warranty, re-visit or refund was refused or ignored"),
        "vague_scam": ("Just says scam or fraud", "calls it a scam or fraud without saying what happened"),
        "other": ("Other", "none of the above"),
    },
    "app_and_support_issues": {
        "no_human_support": ("Can't reach a human", "chatbot useless, no call centre, tickets closed or ignored"),
        "app_bugs_or_booking": ("App bugs or booking trouble", "app crashes or is slow, slots or services not shown, OTP or address problems"),
        "fees_and_refunds": ("Unfair fees or slow refunds", "cancellation or rescheduling fee, charged without service, refund delayed"),
        "changed_without_consent": ("Changed without asking", "booking rescheduled, cancelled or renewed without the customer's consent"),
        "plan_or_amc_service": ("Plan or AMC visits not delivered", "purifier plan, AMC or subscription visits missed or not honoured"),
        "question_not_complaint": ("Asking, not complaining", "a question or request for advice, not a problem report"),
        "other": ("Other", "none of the above"),
    },
    "last_minute_cancellations": {
        "cancelled_near_slot": ("Cancelled close to the slot", "pro or UC cancelled shortly before the booked time"),
        "no_show": ("Nobody turned up", "no one came and there was no cancellation or notice"),
        "rescheduled_without_asking": ("Rescheduled without asking", "time moved by UC or the pro without consent"),
        "repeated": ("Kept happening", "cancelled or no-show two or more times"),
        "money_lost": ("Charged or not refunded", "cancellation fee charged, refund or coupon lost"),
        "other": ("Other", "none of the above"),
    },
    "poor_service_quality": {
        "incomplete_job": ("Job left unfinished", "work incomplete, parts of the job skipped"),
        "damage_during_job": ("Damage during the job", "broke or stained something while working (no dishonesty)"),
        "failed_fix": ("Fix didn't work", "wrong diagnosis or the problem came back soon after"),
        "unskilled": ("Pro lacked skill", "inexperienced, didn't know how to do the job"),
        "rude_or_unprofessional": ("Rude or unprofessional", "rude, lazy, careless hygiene, argued"),
        "other": ("Other", "none of the above"),
    },
    "professional_availability_constraints": {
        "no_slots": ("No slots or no pro available", "no professional or time slot available when needed"),
        "time_keeps_changing": ("Time keeps changing", "repeated rescheduling or time changes"),
        "pro_refused_job": ("Pro refused the job", "professional declined or would not do the task"),
        "no_regular_help": ("Can't get regular help", "wants a repeat or regular professional and can't get one"),
        "other": ("Other", "none of the above"),
    },
}


def _system(theme: str) -> str:
    opts = "\n".join(f"- {k}: {v[1]}" for k, v in SUBS[theme].items())
    return (f"You classify customer posts about Urban Company that were already tagged with the theme '{theme}'.\n"
            f"Pick the ONE sub-reason that best describes what went wrong, using only these ids:\n{opts}\n"
            "Judge from what the post says happened, not from its tone. If two fit, pick the one the customer "
            "complains about most. Return JSON only.")


def _read_cache() -> dict[str, dict]:
    done = {}
    if CACHE.exists():
        for line in CACHE.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                done[r["id"]] = r
            except (json.JSONDecodeError, KeyError):
                continue
    return done


def run():
    df = pd.read_parquet(D / "scored.parquet")
    df = df[df.theme.isin(SUBS)]
    done = _read_cache()
    todo = df[~df.id.isin(done)]
    print(f"sub-reasons: {len(df)} posts in {len(SUBS)} themes, {len(todo)} still to tag")
    fails = 0
    with CACHE.open("a", encoding="utf-8") as f:
        for theme, grp in todo.groupby("theme"):
            ids = list(SUBS[theme])
            item = {"type": "object", "properties": {"sub_reason": {"type": "string", "enum": ids}}, "required": ["sub_reason"]}
            many = {"type": "object", "properties": {"labels": {"type": "array", "items": item}}, "required": ["labels"]}
            rows = list(grp.itertuples())
            for i in range(0, len(rows), BATCH):
                chunk = rows[i:i + BATCH]
                body = "\n\n".join(f"### Post {j + 1}\nReason in their words: {r.reason_own_words}\nPost:\n{str(r.text)[:900]}"
                                   for j, r in enumerate(chunk))
                try:
                    out = llm.chat_json(_system(theme) + f"\nYou will get {len(chunk)} posts; return exactly "
                                        f"{len(chunk)} labels in post order.", body, many, max_tokens=1200)
                except llm.DailyLimit as e:
                    print(f"Daily LLM limit reached ({e}). Re-run after it resets; finished posts are kept.")
                    raise SystemExit(3)
                except Exception as e:  # noqa: BLE001
                    fails += 1
                    print(f"  request failed: {type(e).__name__}")
                    if fails >= 5:
                        raise SystemExit(4)
                    continue
                labs = out.get("labels", [])
                if len(labs) != len(chunk):
                    fails += 1
                    continue
                for r, lab in zip(chunk, labs):
                    sub = lab.get("sub_reason")
                    if sub in SUBS[theme]:
                        rec = {"id": r.id, "theme": theme, "sub_reason": sub, "model": llm.label()}
                        done[r.id] = rec
                        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
    summarise(df, done)


def summarise(df: pd.DataFrame | None = None, done: dict | None = None):
    df = pd.read_parquet(D / "scored.parquet") if df is None else df
    done = _read_cache() if done is None else done
    lab = pd.DataFrame(done.values())
    if lab.empty:
        print("no sub-reasons yet")
        return
    m = df.merge(lab[["id", "sub_reason"]], on="id", how="inner")
    out = {"n_posts": int(len(m)), "themes": {}}
    for theme, g in m.groupby("theme"):
        rows = []
        for sub, s in g.groupby("sub_reason"):
            left = s[s.repeat_signal == "didnt_return"]
            ex = (left if len(left) else s).reason_own_words.dropna().head(3).tolist()
            rows.append({"id": sub, "name": SUBS[theme][sub][0], "what": SUBS[theme][sub][1],
                         "posts": int(len(s)), "leavers": int(len(left)), "examples": ex})
        out["themes"][theme] = sorted(rows, key=lambda r: (-r["posts"], -r["leavers"]))
    (D / "subthemes.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    from . import runlog
    runlog.log("7b_subthemes", {"posts": int(len(m)), "themes": len(out["themes"])},
               [{"source": t, "text": r[0]["name"], "note": f"{r[0]['posts']} posts"} for t, r in out["themes"].items()][:4])
    for t, r in out["themes"].items():
        print(t, [(x["name"], x["posts"], x["leavers"]) for x in r])


if __name__ == "__main__":
    run()
