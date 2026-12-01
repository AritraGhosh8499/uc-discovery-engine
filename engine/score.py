"""Steps 4-5: correct for bias, then score opportunity areas.

Bias handling (nothing is dropped):
  view A  "bad experience"   tone = negative,          not a who-do-I-call post
  view B  "no complaint"     tone = neutral/positive,  not a who-do-I-call post
  view C  "who do I call?"   recommendation-seeking posts: proxy for silent churners
Source weighting: Play Store has far more items than Reddit, so each item gets
weight = sqrt(N / (k * n_source)), i.e. big sources count for less per item but are not
flattened to equal.

Opportunity score for a theme inside a view:
  score = weighted frequency x severity x repeat link
    weighted frequency = theme's share of the view (source-weighted)
    severity           = mean LLM severity (1-3) of the theme's posts in that view
    repeat link        = (share of didn't-return posts with this theme + a)
                         / (share of returned posts with this theme + a)   [a = 0.02, clipped 0.5..4]
Output: data/scores.json (top-5 table, per-view tables, churn share, cuts)
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import schema

ROOT = Path(__file__).resolve().parent.parent
ALPHA = 0.02
OUT_OF_SCOPE = re.compile(r"price|pricing|cost|discount|expens|membership|plus|fee|professional.*(pay|commission)", re.I)
VIEWS = {"A_bad_experience": "Bad experience", "B_no_complaint": "No complaint", "C_who_do_i_call": "Who do I call?"}


def assign_views(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    from .label import asks_who_to_call
    wdic = asks_who_to_call(df)
    df["view"] = np.where(wdic, "C_who_do_i_call",
                          np.where(df.tone == "negative", "A_bad_experience", "B_no_complaint"))
    n, k = len(df), df.source.nunique()
    counts = df.source.value_counts()
    df["w"] = df.source.map(lambda s: math.sqrt(n / (k * counts[s])))
    alt_known = ~df.alternative_used.isin(["none", "unknown"]) & df.alternative_used.notna()
    df["churn_signal"] = (df.repeat_signal == "didnt_return") | ((df.view == "C_who_do_i_call") & alt_known)
    return df


def repeat_link(df: pd.DataFrame) -> pd.Series:
    """Lift: a theme's share among posts that say they didn't come back, divided by its share among all posts.
    (The first version divided by the share among 'came back' posts, but those were all praise posts, so every
    complaint theme hit the 4.0 cap and the factor stopped telling themes apart. Logged in corrections.csv.)"""
    d = df[df.repeat_signal == "didnt_return"]
    pd_ = d.groupby("theme").w.sum() / max(d.w.sum(), 1e-9)
    pall = df.groupby("theme").w.sum() / max(df.w.sum(), 1e-9)
    themes = df.theme.dropna().unique()
    link = (pd_.reindex(themes).fillna(0) + ALPHA) / (pall.reindex(themes).fillna(0) + ALPHA)
    return link.clip(0.5, 4)


def score_view(v: pd.DataFrame, link: pd.Series, names: dict) -> pd.DataFrame:
    tot = v.w.sum()
    g = v.groupby("theme").agg(n=("id", "size"), wsum=("w", "sum"), severity=("severity", "mean"),
                               churn=("churn_signal", "mean"))
    g["freq"] = g.wsum / tot
    g["repeat_link"] = link.reindex(g.index).fillna(1.0)
    g["score"] = g.freq * g.severity.fillna(1) * g.repeat_link
    g["theme_name"] = [names.get(t, t) for t in g.index]
    g["out_of_scope"] = [bool(OUT_OF_SCOPE.search(names.get(t, t))) for t in g.index]
    return g.sort_values("score", ascending=False).round(4)


def quotes(df, theme, view, k=2):
    s = df[(df.theme == theme) & (df.view == view)].sort_values("severity", ascending=False)
    return [{"text": r.text[:280], "source": r.source, "url": r.url} for r in s.head(k).itertuples()]


# "Trust broken" describes an outcome, not what happened, so no single team can act on it (Aritra, 1 Dec).
# Its posts are re-assigned to concrete themes using the sub-reason tags from engine/subthemes.py.
# Posts that only say "scam" or "fraud", with no concrete incident, go to "other".
TRUST_SPLIT = {"upsold_or_misdiagnosed": "upsold_or_misdiagnosed", "damaged_property": "damage_or_theft",
               "theft_safety_harassment": "damage_or_theft", "warranty_or_refund_refused": "warranty_refused",
               "vague_scam": "other", "other": "other"}
SPLIT_NAMES = {"upsold_or_misdiagnosed": "Upsold or misdiagnosed: unneeded parts, wrong diagnosis, inflated quote",
               "damage_or_theft": "Damage or theft: belongings damaged or stolen, no accountability",
               "warranty_refused": "Warranty or redo refused after a failed repair"}


def split_trust(df: pd.DataFrame) -> pd.DataFrame:
    p = ROOT / "data" / "subtheme_labels.jsonl"
    if not p.exists():
        return df
    sub = pd.DataFrame([json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()])
    sub = sub[sub.theme == "trust_broken"].set_index("id").sub_reason
    df = df.copy()
    df["theme_original"] = df.theme
    m = df.theme == "trust_broken"
    df.loc[m, "theme"] = df.loc[m, "id"].map(sub).map(TRUST_SPLIT).fillna("other")
    return df


def run():
    df = pd.read_parquet(ROOT / "data" / "labelled.parquet")
    df = df[df.theme.notna() & (df.relevant != False) & (df.category != "instahelp")]  # noqa: E712  (metric excludes InstaHelp)
    df = split_trust(df)
    df = assign_views(df)
    themes = schema.codebook()
    names = {t["id"]: t["name"] for t in themes} | SPLIT_NAMES
    link = repeat_link(df)

    churn_total = df[df.churn_signal].w.sum()
    churn_share = {v: round(float(df[(df.view == v) & df.churn_signal].w.sum() / max(churn_total, 1e-9)), 3)
                   for v in VIEWS}
    per_view = {v: score_view(df[df.view == v], link, names) for v in VIEWS}

    # Combined ranking: each view's scores weighted by that view's share of churn signal.
    comb = pd.concat([per_view[v].score * churn_share[v] for v in VIEWS], axis=1).fillna(0).sum(axis=1)
    comb = comb.sort_values(ascending=False)
    top = []
    for t in comb.index:
        if bool(OUT_OF_SCOPE.search(names.get(t, t))) or t == "other" or names.get(t, "").lower().startswith("other"):
            continue
        best_view = max(VIEWS, key=lambda v: per_view[v].score.get(t, 0) * churn_share[v])
        pv = per_view[best_view].loc[t]
        sub = df[df.theme == t]
        top.append({
            "theme": t, "theme_name": names.get(t, t), "combined_score": round(float(comb[t]), 4),
            "lead_view": VIEWS[best_view], "posts": int(len(sub)),
            "freq_in_lead_view": float(pv.freq), "severity": float(pv.severity), "repeat_link": float(pv.repeat_link),
            "top_category": sub.category.value_counts().index[0] if len(sub) else None,
            "top_alternative": sub[~sub.alternative_used.isin(["unknown", "none"])].alternative_used.value_counts().index[0]
            if (~sub.alternative_used.isin(["unknown", "none"])).any() else "unknown",
            "quotes": quotes(df, t, best_view),
            # Plain-language numbers for the story page
            "share_of_lead_view": round(float(pv.freq), 3),
            "share_of_didnt_return": round(float(df[(df.repeat_signal == "didnt_return") & (df.theme == t)].w.sum()
                                                 / max(df[df.repeat_signal == "didnt_return"].w.sum(), 1e-9)), 3),
        })
        if len(top) == 5:
            break

    cuts = {}
    for col in ("category", "city", "household_type"):
        vc = df[col].value_counts()
        keep = [c for c in vc.index if c != "unknown" and vc[c] >= 15][:8]
        cuts[col] = {}
        for c in keep:
            sub = df[df[col] == c]
            s = pd.concat([score_view(sub[sub.view == v], link, names).score * churn_share[v]
                           for v in VIEWS if (sub.view == v).any()], axis=1).fillna(0).sum(axis=1)
            cuts[col][c] = {"n": int(len(sub)), "top": [{"theme": names.get(t, t), "score": round(float(x), 4)}
                                                       for t, x in s.sort_values(ascending=False).head(3).items()]}

    out = {
        "n_scored": int(len(df)),
        "view_sizes": df.view.value_counts().to_dict(),
        "churn_share": churn_share,
        "repeat_known": df.repeat_signal.value_counts().to_dict(),
        "top5": top,
        "per_view": {v: per_view[v].reset_index().to_dict(orient="records") for v in VIEWS},
        "repeat_link": link.round(3).to_dict(),
        "cuts": cuts,
        "alternatives": df[df.view == "C_who_do_i_call"].alternative_used.value_counts().to_dict(),
    }
    (ROOT / "data" / "scores.json").write_text(json.dumps(out, indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    df.to_parquet(ROOT / "data" / "scored.parquet", index=False)
    from . import runlog
    runlog.log("7_score", {"scored": out["n_scored"], "view_sizes": out["view_sizes"], "churn_share": churn_share,
                           "top5": [f"{t['theme_name']} ({t['combined_score']:.3f}, {t['lead_view']})" for t in top]},
               [{"source": t["theme_name"], "text": t["quotes"][0]["text"] if t["quotes"] else "", "note": t["lead_view"]}
                for t in top])
    print(json.dumps({k: out[k] for k in ("n_scored", "view_sizes", "churn_share")}, indent=2))
    for t in top:
        print(f"{t['combined_score']:.4f}  {t['theme_name']}  ({t['lead_view']})")
    return out


if __name__ == "__main__":
    run()
