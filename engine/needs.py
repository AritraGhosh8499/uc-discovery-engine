"""Step 9: unmet needs (brief question 8).

Two AI passes over what customers said they expected and why they left or stayed:
  1. propose  - gpt-oss-120b reads a sample of these statements and names 6-10 recurring unmet needs
  2. assign   - gpt-oss-20b puts every statement into one of those needs (or "none")
Code then counts posts and leavers per need.

  python -m engine.needs      -> data/needs_labels.jsonl (cache), data/unmet_needs.json

Needs GROQ_API_KEY. Safe to re-run: cached posts are skipped; the daily limit stops cleanly.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import llm

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data"
CACHE = D / "needs_labels.jsonl"
DEF = D / "needs_codebook.json"
BATCH = 25
BLANK = {"", "unknown", "none", "n/a", "nan"}


def statements() -> pd.DataFrame:
    df = pd.read_parquet(D / "scored.parquet")
    exp = df.expectation_after.fillna("").astype(str)
    why = df.reason_own_words.fillna("").astype(str)
    df["statement"] = [" | ".join(x for x in (f"expected: {e}" if e.lower() not in BLANK else "",
                                              f"said: {w}" if w.lower() not in BLANK else "") if x)
                       for e, w in zip(exp, why)]
    return df[(df.statement != "") & (df.theme != "positive_experience_loyalty")]


def propose(df: pd.DataFrame) -> list[dict]:
    if DEF.exists():
        return json.loads(DEF.read_text(encoding="utf-8"))["needs"]
    sample = df.sample(min(160, len(df)), random_state=7)
    body = "\n".join(f"- {s[:160]}" for s in sample.statement)
    schema = {"type": "object", "properties": {"needs": {"type": "array", "items": {
        "type": "object", "properties": {"id": {"type": "string"}, "name": {"type": "string"}, "what": {"type": "string"}},
        "required": ["id", "name", "what"]}}}, "required": ["needs"]}
    system = ("You analyse what customers of an Indian home-services app expected and why they did or did not book again. "
              "From the statements, name 6 to 10 UNMET NEEDS that recur across many customers: something customers want "
              "that they are not reliably getting. Each need: id (snake_case), name (3-6 plain words, customer's view, e.g. "
              "'A repair that stays fixed'), what (one plain sentence). Do not include price cuts, discounts or memberships "
              "(out of scope). Do not invent needs that the statements don't show. Return JSON only.")
    out = llm.chat_json(system, body, schema, max_tokens=2500, model=llm.MODEL_DISCOVERY)
    needs = [n for n in out.get("needs", []) if n.get("id") and n.get("name")][:10]
    DEF.write_text(json.dumps({"needs": needs, "model": llm.MODEL_DISCOVERY, "sample": len(sample)}, indent=2,
                              ensure_ascii=False), encoding="utf-8")
    return needs


def _cache() -> dict:
    done = {}
    if CACHE.exists():
        for line in CACHE.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                done[r["id"]] = r["need"]
            except (json.JSONDecodeError, KeyError):
                continue
    return done


def assign(df: pd.DataFrame, needs: list[dict]) -> dict:
    ids = [n["id"] for n in needs] + ["none"]
    opts = "\n".join(f"- {n['id']}: {n['name']}. {n['what']}" for n in needs) + "\n- none: no unmet need is stated"
    item = {"type": "object", "properties": {"need": {"type": "string", "enum": ids}}, "required": ["need"]}
    many = {"type": "object", "properties": {"labels": {"type": "array", "items": item}}, "required": ["labels"]}
    done = _cache()
    rows = [r for r in df.itertuples() if r.id not in done]
    print(f"needs: {len(df)} statements, {len(rows)} still to assign")
    fails = 0
    with CACHE.open("a", encoding="utf-8") as f:
        for i in range(0, len(rows), BATCH):
            chunk = rows[i:i + BATCH]
            body = "\n".join(f"{j + 1}. {r.statement[:220]}" for j, r in enumerate(chunk))
            system = (f"Assign each customer statement to the ONE unmet need it shows, using only these ids:\n{opts}\n"
                      f"Return exactly {len(chunk)} labels in order. JSON only.")
            try:
                out = llm.chat_json(system, body, many, max_tokens=1500)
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
                if lab.get("need") in ids:
                    done[r.id] = lab["need"]
                    f.write(json.dumps({"id": r.id, "need": lab["need"]}, ensure_ascii=False) + "\n")
            f.flush()
    return done


def summarise(df: pd.DataFrame, needs: list[dict], done: dict):
    m = df.assign(need=df.id.map(done)).dropna(subset=["need"])
    m = m[m.need != "none"]
    out = []
    for n in needs:
        g = m[m.need == n["id"]]
        if not len(g):
            continue
        left = g[g.repeat_signal == "didnt_return"]
        out.append({"id": n["id"], "name": n["name"], "what": n["what"], "posts": int(len(g)), "leavers": int(len(left)),
                    "examples": (left if len(left) else g).reason_own_words.dropna().head(3).tolist()})
    out.sort(key=lambda x: (-x["posts"], -x["leavers"]))
    top = out[:2]
    summary = ("The needs that come up most: " + " and ".join(f"“{x['name']}” ({x['posts']} posts)" for x in top) + "."
               if top else "")
    res = {"summary": summary, "n_posts": int(len(m)), "n_statements": int(len(df)), "needs": out}
    (D / "unmet_needs.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    from . import runlog
    runlog.log("9_needs", {"statements": int(len(df)), "with_need": int(len(m)), "needs": len(out)},
               [{"source": "need", "text": x["name"], "note": f"{x['posts']} posts · {x['leavers']} left"} for x in out[:4]])
    for x in out:
        print(f"{x['posts']:>4}  {x['leavers']:>3} left  {x['name']}")


def run():
    df = statements()
    needs = propose(df)
    print("needs found:", [n["name"] for n in needs])
    done = assign(df, needs)
    summarise(df, needs, done)


if __name__ == "__main__":
    run()
