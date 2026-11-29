"""Step 6: validation for the AI Evidence Log.

  python -m engine.validate golden-make     -> data/golden_set_to_label.csv  (20 items, AI labels hidden)
  python -m engine.validate golden-score    -> reads data/golden_set_labelled.csv, writes data/golden_report.json
  python -m engine.validate bertopic        -> BERTopic cluster vs LLM theme agreement on the discovery sample
  data/corrections.csv                       -> corrections log (AI value, corrected value, why)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from . import schema

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data"
FIELDS = ["theme", "tone", "wdic", "repeat_signal", "alternative_used", "category", "metric_step"]


def golden_make(n: int = 20, seed: int = 11):
    df = pd.read_parquet(D / "scored.parquet")
    # Stratify: 7 bad-experience, 7 no-complaint, 6 who-do-I-call, spread across sources.
    want = {"A_bad_experience": 7, "B_no_complaint": 7, "C_who_do_i_call": 6}
    parts = []
    for v, k in want.items():
        sub = df[(df.view == v) & (df.n_words.between(12, 180))]
        # at most 3 per source so one source can't dominate, then k at random
        capped = sub.sample(frac=1, random_state=seed).groupby("source").head(3)
        parts.append(capped.sample(min(k, len(capped)), random_state=seed))
    g = pd.concat(parts)
    if len(g) < n:  # a view had too few eligible posts per source (view C is mostly Reddit): top up at random
        rest = df[~df.id.isin(g.id) & df.n_words.between(12, 180)]
        g = pd.concat([g, rest.sample(min(n - len(g), len(rest)), random_state=seed)])
    g = g.head(n)
    g[["id", "source", "text"] + FIELDS].to_csv(D / "golden_ai_labels.csv", index=False)
    blank = g[["id", "source", "text"]].copy()
    for f in FIELDS:
        blank[f] = ""
    blank.to_csv(D / "golden_set_to_label.csv", index=False)
    print(f"wrote {len(blank)} items -> golden_set_to_label.csv")


def golden_score():
    ai = pd.read_csv(D / "golden_ai_labels.csv").set_index("id")
    hu = pd.read_csv(D / "golden_set_labelled.csv").set_index("id")
    rows, fails = {}, []
    for f in [f for f in FIELDS if f in hu.columns]:
        a = ai[f].reindex(hu.index).fillna("").astype(str).str.lower().str.strip()
        h = hu[f].fillna("").astype(str).str.lower().str.strip()
        tagged = ~h.isin(["", "nan"])  # fields Aritra left blank are skipped, not counted as agreement
        if not tagged.any():
            continue
        ok = (a == h)[tagged]
        rows[f] = round(float(ok.mean()), 3)
        for i in ok[~ok].index:
            fails.append({"id": i, "field": f, "ai": a[i], "human": h[i], "text": hu.loc[i, "text"][:200]})
    overall = round(sum(rows.values()) / len(rows), 3)
    theme_agree = rows["theme"]
    rep = {"per_field_agreement": rows, "overall": overall, "theme_agreement": theme_agree,
           "n_items": len(hu), "failures": fails}
    (D / "golden_report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    # Every disagreement is a candidate correction; Aritra keeps the 2-3 that matter in corrections.csv.
    pd.DataFrame(fails).to_csv(D / "golden_disagreements.csv", index=False)
    from . import runlog
    old = runlog.read().get("8_validate", {}).get("stats", {})
    runlog.log("8_validate", dict(old, golden_items=len(hu), golden_overall=overall, golden_per_field=rows,
                                  corrections=int(len(pd.read_csv(D / "corrections.csv")))),
               [{"source": f["field"], "text": f["text"], "note": f"AI: {f['ai']} · human: {f['human']}"} for f in fails[:4]])
    print(json.dumps({k: rep[k] for k in ("per_field_agreement", "overall")}, indent=2))


def bertopic_agreement():
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

    s = pd.read_parquet(D / "discovery_sample.parquet")
    lab = pd.read_parquet(D / "labelled.parquet")[["id", "theme"]]
    s = s.merge(lab, on="id", how="inner")
    s = s[(s.bertopic != -1) & s.theme.notna()]  # only posts both methods labelled
    themes = schema.codebook()
    # A cluster "agrees" with the LLM if its's theme is one of the themes built from that cluster.
    allowed = {}
    for t in themes:
        for c in t.get("source_clusters", []):
            allowed.setdefault(c, set()).add(t["id"])
    s["agree"] = [th in allowed.get(c, set()) for c, th in zip(s.bertopic, s.theme)]
    rep = {"n": int(len(s)), "cluster_theme_agreement": round(float(s.agree.mean()), 3),
           "adjusted_rand": round(float(adjusted_rand_score(s.bertopic, s.theme)), 3),
           "nmi": round(float(normalized_mutual_info_score(s.bertopic, s.theme)), 3),
           "crosstab": pd.crosstab(s.bertopic, s.theme).to_dict()}
    (D / "bertopic_agreement.json").write_text(json.dumps(rep, indent=2, default=str), encoding="utf-8")
    from . import runlog
    cur = runlog.read().get("8_validate", {})
    runlog.log("8_validate", dict(cur.get("stats", {}), bertopic_agreement=rep["cluster_theme_agreement"],
                                  adjusted_rand=rep["adjusted_rand"]), cur.get("samples"))
    print({k: rep[k] for k in ("n", "cluster_theme_agreement", "adjusted_rand", "nmi")})


if __name__ == "__main__":
    {"golden-make": golden_make, "golden-score": golden_score, "bertopic": bertopic_agreement}[sys.argv[1]]()
