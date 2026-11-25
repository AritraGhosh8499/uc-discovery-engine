"""Step 3b: label every post.

  tone     : cardiffnlp/twitter-xlm-roberta-base-sentiment  (negative / neutral / positive)
  wdic     : facebook/bart-large-mnli zero-shot -> "Who do I call?" recommendation-seeking flag
  struct   : LLM (Groq / xAI / Claude, see llm.py) -> theme + 13 structured fields (see schema.py)

Output: data/labelled.parquet
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pandas as pd

from . import llm, schema

ROOT = Path(__file__).resolve().parent.parent
TONE_MODEL = "cardiffnlp/twitter-xlm-roberta-base-sentiment"
NLI_MODEL = "facebook/bart-large-mnli"
WDIC_LABELS = ["asking for a recommendation of a service provider",
               "sharing an experience or opinion"]


def _device() -> int:
    """GPU 0 if one is available (e.g. Colab T4), else CPU. Same models and outputs either way."""
    try:
        import torch
        return 0 if torch.cuda.is_available() else -1
    except ImportError:
        return -1


def tone(texts: list[str]) -> list[dict]:
    from transformers import pipeline
    clf = pipeline("sentiment-analysis", model=TONE_MODEL, tokenizer=TONE_MODEL, truncation=True, max_length=256,
                   device=_device())
    out = clf(texts, batch_size=64)
    return [{"tone": o["label"].lower(), "tone_score": round(o["score"], 3)} for o in out]


def who_do_i_call(texts: list[str]) -> list[dict]:
    from transformers import pipeline
    zs = pipeline("zero-shot-classification", model=NLI_MODEL, device=_device())
    res = []
    for i in range(0, len(texts), 16):
        for o in zs([t[:1000] for t in texts[i:i + 16]], WDIC_LABELS, hypothesis_template="This text is {}."):
            p = dict(zip(o["labels"], o["scores"]))[WDIC_LABELS[0]]
            res.append({"wdic_score": round(p, 3), "wdic": p >= 0.6})
    return res


def asks_who_to_call(df: pd.DataFrame) -> pd.Series:
    """View C rule, shared with scoring. The zero-shot flag alone missed clear requests such as
    "Please suggest a good RO water purifier" (score 0.41), so a post also counts when it is the opening post
    of a thread found by a recommendation search ("who do I call?"), or such a thread's reply scores >= 0.4."""
    is_post = df.meta.map(lambda m: bool((m or {}).get("is_post"))) if "meta" in df else False
    from_search = df.kind == "who_do_i_call"
    return (df.wdic.fillna(False).astype(bool)
            | (from_search & is_post)
            | (from_search & (df.wdic_score.fillna(0) >= 0.4)))


def _user_msg(r, limit: int = 2500) -> str:
    sub = (r.meta or {}).get("subreddit", "")
    ctx = f"Source: {r.source} {r.source_detail}" + (f" | parent thread: {r.meta.get('parent_title')}" if r.meta and r.meta.get("parent_title") else "")
    rating = f" | star rating: {int(r.rating)}" if pd.notna(r.rating) else ""
    return f"{ctx}{rating}\nPost:\n{r.text[:limit]}" + (f"\n(subreddit: r/{sub})" if sub else "")


def llm_label_all(df: pd.DataFrame, workers: int | None = None) -> dict[str, dict]:
    """Label every post with the configured LLM. Results are appended to data/llm_labels.jsonl as they
    arrive, so a run stopped by a daily rate limit simply resumes next time from where it left off."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    themes = schema.codebook()
    sys_p = schema.system_prompt(themes)
    js = schema.schema([t["id"] for t in themes])
    cache = ROOT / "data" / "llm_labels.jsonl"
    done: dict[str, dict] = {}
    if cache.exists():
        for line in cache.read_text(encoding="utf-8").splitlines():
            try:  # a copy taken mid-write can end in a half line; skip it, that post is simply redone
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            done[r["id"]] = r["label"]
    todo = [r for r in df.itertuples() if r.id not in done]
    print(f"[{llm.label()}] already labelled {len(done)}, to do {len(todo)}")
    workers = workers or int(os.environ.get("UC_LLM_WORKERS", "3"))
    k = max(1, int(os.environ.get("UC_LABEL_BATCH", "1")))  # posts per request; 10 saves ~70% tokens
    groups = [todo[i:i + k] for i in range(0, len(todo), k)]
    fails, first_err, start = 0, "", len(done)
    with cache.open("a", encoding="utf-8") as f, ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(_label_group, sys_p, js, g): g for g in groups}
        for i, fu in enumerate(as_completed(futs), 1):
            try:
                labs = fu.result()
            except llm.DailyLimit as e:
                ex.shutdown(wait=False, cancel_futures=True)
                f.flush()
                msg = (f"Daily limit reached at {len(done)} of {len(df)} posts. Progress is saved; "
                       f"run again in about {e.retry_in} to continue from here.")
                print(msg)
                from . import runlog
                runlog.progress("6_label", msg, labelled=len(done), target=len(df), status="paused",
                                retry_in=e.retry_in)
                raise SystemExit(3)
            except Exception as e:  # noqa: BLE001
                fails += 1
                first_err = first_err or re.sub(r"(gsk_|xai-|sk-)\w+", "***", f"{type(e).__name__}: {str(e)[:300]}" + (f" (cause: {type(e.__cause__).__name__}: {str(e.__cause__)[:200]})" if e.__cause__ else ""))
                if fails >= 5 and len(done) == start:  # nothing has worked yet: stop and say why
                    ex.shutdown(wait=False, cancel_futures=True)
                    msg = f"Stopped: the first {fails} AI requests all failed. First error: {first_err}"
                    print(msg)
                    from . import runlog
                    runlog.progress("6_label", msg, labelled=len(done), target=len(df), status="error")
                    raise SystemExit(4)
                if "rate" in str(e).lower() and fails > 20:
                    print("Too many rate-limit failures; stopping. Re-run later to resume.")
                    ex.shutdown(cancel_futures=True)
                    break
                continue
            for pid, lab in labs.items():
                done[pid] = lab
                f.write(json.dumps({"id": pid, "model": llm.label(), "label": lab}, ensure_ascii=False) + "\n")
            f.flush()
            if i % 5 == 0:
                print(f"  {i}/{len(groups)} requests")
                from . import runlog
                runlog.progress("6_label", f"labelling with {llm.label()}", labelled=len(done), target=len(df))
    print(f"labels: {len(done)}/{len(df)}  failures this run: {fails}")
    return done


def _label_group(sys_p: str, js: dict, group: list) -> dict[str, dict]:
    """One post -> one call. Several posts -> one call returning {"labels": [...]} in the same order.
    Items that fail validation are skipped (not cached), so the next run retries them."""
    if len(group) == 1:
        return {group[0].id: llm.chat_json(sys_p, _user_msg(group[0]), js)}
    many = {"type": "object", "properties": {"labels": {"type": "array", "items": js,
                                                          "description": f"exactly {len(group)} objects, in post order"}}}
    body = "\n\n".join(f"### Post {i + 1}\n{_user_msg(r, limit=1200)}" for i, r in enumerate(group))
    system = sys_p + f"\nYou will get {len(group)} posts; label each one separately."
    # Groq's free tier rejects any request whose input + max_tokens exceeds its tokens-per-minute cap
    # (8,000 for gpt-oss-20b), so size the reply budget to fit under UC_TPM.
    est_in = (len(system) + len(body) + len(llm._schema_hint(many))) // 3
    budget = int(os.environ.get("UC_TPM", "8000")) - 300 - est_in
    out = llm.chat_json(system, body, many, max_tokens=max(800, min(450 * len(group), budget)))
    labs = out.get("labels", [])
    res = {}
    if len(labs) == len(group):
        for r, lab in zip(group, labs):
            try:
                llm._check_enums(lab, js)
                res[r.id] = lab
            except ValueError:
                pass
    return res


def label_one(text: str, source: str = "pasted") -> dict:
    """Live path for the demo box: same prompt and schema, one call."""
    themes = schema.codebook()
    return llm.chat_json(schema.system_prompt(themes), f"Source: {source}\nPost:\n{text[:2500]}",
                         schema.schema([t["id"] for t in themes]))


def run():
    from . import runlog
    runlog.start("5_tone_wdic", "running tone and who-do-I-call models...")
    df = pd.read_parquet(ROOT / "data" / "clean.parquet")
    partial = ROOT / "data" / "labelled_partial.parquet"
    prev = pd.read_parquet(partial) if partial.exists() else None
    if prev is not None and set(prev.id) == set(df.id) and {"tone", "wdic"} <= set(prev.columns):
        print("tone and who-do-I-call already done for these posts; reusing them")
        df = prev
    else:
        texts = df.text.tolist()
        t = pd.DataFrame(tone(texts), index=df.index)
        # "Who do I call?" posts are requests for a provider; store/YouTube reviews rate a service already
        # used, so the slow zero-shot model runs only on the sources set in UC_WDIC_SOURCES (default: all).
        srcs = [x.strip() for x in os.environ.get("UC_WDIC_SOURCES", "").split(",") if x.strip()]
        on = df.source.isin(srcs) if srcs else pd.Series(True, index=df.index)
        w = pd.DataFrame({"wdic_score": 0.0, "wdic": False}, index=df.index)
        if on.any():
            w.loc[on] = pd.DataFrame(who_do_i_call(df.loc[on, "text"].tolist()), index=df.index[on]).values
        w["wdic"] = w["wdic"].astype(bool)
        w["wdic_score"] = w["wdic_score"].astype(float)
        print(f"who-do-I-call checked on {int(on.sum())} posts" + (f" (sources: {', '.join(srcs)})" if srcs else ""))
        df = pd.concat([df, t, w], axis=1)
        df.to_parquet(partial, index=False)
    from . import runlog
    runlog.log("5_tone_wdic", {"posts": len(df), "tone": df.tone.value_counts().to_dict(),
                               "who_do_i_call": int(df.wdic.sum()), "tone_model": TONE_MODEL, "wdic_model": NLI_MODEL},
               [dict(x, note="flagged: who do I call?") for x in runlog.sample_rows(df[df.wdic].sort_values("wdic_score", ascending=False), 3)]
               + [dict(x, note="tone: negative") for x in runlog.sample_rows(df[df.tone == "negative"], 2)])

    todo = df[~df.low_info]
    cap = int(os.environ.get("UC_LABEL_MAX", "0"))  # e.g. 1000 -> balanced ~1/3 per view
    if cap and cap < len(todo):
        view = pd.Series("B", index=todo.index).mask(todo.tone == "negative", "A").mask(asks_who_to_call(todo), "C")
        per = cap // 3
        parts = [todo[view == v].sample(min(per, int((view == v).sum())), random_state=3) for v in "ABC"]
        picked = pd.concat(parts)
        rest = todo.drop(picked.index)
        todo = pd.concat([picked, rest.sample(min(cap - len(picked), len(rest)), random_state=3)])
        print(f"labelling a balanced subset of {len(todo)} posts: {view[todo.index].value_counts().to_dict()}")
    lab = llm_label_all(todo)
    if not lab:
        raise SystemExit("No AI labels were produced; see the error above. Nothing was scored.")
    L = pd.DataFrame.from_dict(lab, orient="index")
    L.index.name = "id"
    df = df.merge(L.reset_index(), on="id", how="left")
    df.to_parquet(ROOT / "data" / "labelled.parquet", index=False)
    lab_df = df[df.theme.notna()]
    runlog.log("6_label", {"eligible": int((~df.low_info).sum()), "labelled": len(lab_df), "model": llm.label(),
                           "batch_size": int(os.environ.get("UC_LABEL_BATCH", "1")),
                           "theme": lab_df.theme.value_counts().to_dict(),
                           "repeat_signal": lab_df.repeat_signal.value_counts().to_dict(),
                           "alternative_used": lab_df.alternative_used.value_counts().to_dict(),
                           "metric_step": lab_df.metric_step.value_counts().to_dict()},
               [{"source": r.source, "text": r.text[:300],
                 "note": f"theme={r.theme} · repeat={r.repeat_signal} · alt={r.alternative_used} · step={r.metric_step}"}
                for r in lab_df.sample(min(5, len(lab_df)), random_state=1).itertuples()])
    print(df[["tone", "wdic", "theme", "repeat_signal"]].describe(include="all"))


if __name__ == "__main__":
    run()
