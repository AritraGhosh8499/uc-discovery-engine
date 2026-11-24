"""Step 3a: discover themes on a ~300-post sample and draft a codebook.

  clean.parquet --(stratified sample)--> 300 posts
     --(sentence-transformers embeddings)--> BERTopic clusters
     --(LLM: name + define each cluster, pick 2 quotes)--> cluster cards
     --(LLM: merge/split into 12-20 themes)--> data/codebook_draft.json + .md

The draft is a CHECKPOINT: Aritra reviews it, edits, and only then is it frozen
as data/codebook.json, which the labelling step reads.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from pydantic import BaseModel, Field

from . import llm

ROOT = Path(__file__).resolve().parent.parent
EMB_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"  # handles Hinglish
SAMPLE_N = 300
SEED = 7


class ClusterCard(BaseModel):
    name: str = Field(description="2-5 word theme name, plain words")
    definition: str = Field(description="One sentence: what a post must say to belong here")
    quote_1: str
    quote_2: str
    is_noise: bool = Field(description="True if the cluster has no coherent theme")


class Theme(BaseModel):
    id: str = Field(description="snake_case id")
    name: str
    definition: str = Field(description="Inclusion rule, one or two sentences")
    not_this: str = Field(description="Closest neighbouring theme and how to tell them apart")
    driver_type: str = Field(description="One of: bad_experience, no_complaint_drift, need_and_alternative, structural")
    severity_hint: int = Field(description="1-3: how directly this theme can stop a repeat booking")
    quote_1: str
    quote_2: str
    source_clusters: list[int]


class Codebook(BaseModel):
    themes: list[Theme]
    notes: str = Field(description="Merges/splits made and anything a human reviewer should check")


def sample(df: pd.DataFrame) -> pd.DataFrame:
    pool = df[~df.low_info].copy()
    # Stratify so Play Store volume does not drown Reddit and the "who do I call?" posts.
    quota = {"play_store": 110, "app_store": 40, "reddit": 100, "youtube": 35, "trustpilot": 15}
    parts = []
    for src, n in quota.items():
        sub = pool[pool.source == src]
        if src == "reddit":  # half UC mentions, half need posts
            for k in ("uc_mention", "who_do_i_call"):
                s2 = sub[sub.kind == k]
                parts.append(s2.sample(min(n // 2, len(s2)), random_state=SEED))
        else:
            parts.append(sub.sample(min(n, len(sub)), random_state=SEED))
    out = pd.concat(parts)
    if len(out) < SAMPLE_N:  # top up from whatever is left
        rest = pool.drop(out.index)
        out = pd.concat([out, rest.sample(min(SAMPLE_N - len(out), len(rest)), random_state=SEED)])
    return out.reset_index(drop=True)


def cluster(s: pd.DataFrame):
    from bertopic import BERTopic
    from hdbscan import HDBSCAN
    from sentence_transformers import SentenceTransformer
    from umap import UMAP

    emb_model = SentenceTransformer(EMB_MODEL)
    emb = emb_model.encode(s.text.tolist(), show_progress_bar=True)
    tm = BERTopic(
        embedding_model=emb_model,
        umap_model=UMAP(n_neighbors=10, n_components=5, min_dist=0.0, metric="cosine", random_state=SEED),
        hdbscan_model=HDBSCAN(min_cluster_size=6, min_samples=3, prediction_data=True),
        min_topic_size=6,
    )
    topics, _ = tm.fit_transform(s.text.tolist(), emb)
    return tm, topics, emb


SYS_CARD = """You are helping a product manager study why Urban Company (UC) customers in India do or do not
book again within 90 days. You will see posts that a clustering model grouped together.
Name the shared theme in plain words, write a one-sentence inclusion rule, and pick the two most
representative quotes verbatim (trim to <= 30 words). Themes should be about REASONS or NEEDS
(why someone would or would not book again, or how they solve a home-service need), not generic praise."""

SYS_BOOK = """You are building a codebook for labelling public posts about Urban Company and home-service needs
in India. The goal metric is: share of customers who complete another booking within 90 days of a completed
booking in a core category (InstaHelp excluded). Solutions cannot use discounts, pricing, memberships or
changes to professionals' terms, but the codebook should still record those themes if customers raise them.

From the cluster cards, produce 12-20 themes that are:
- mutually exclusive enough to label consistently (write a 'not_this' rule against the closest neighbour),
- collectively exhaustive for repeat-booking reasons, including reasons when NOTHING went wrong
  (e.g. 'need is infrequent', 'forgot UC exists', 'went direct to the same professional', 'society/WhatsApp group'),
- tagged with a driver_type: bad_experience | no_complaint_drift | need_and_alternative | structural.
Merge near-duplicate clusters, drop noise, and ADD a theme only if it is clearly implied by several posts.
Always include a catch-all 'other' theme last."""


def run():
    from . import runlog
    runlog.start("3_discover", "embedding and clustering the sample...")
    df = pd.read_parquet(ROOT / "data" / "clean.parquet")
    s = sample(df)
    tm, topics, _ = cluster(s)
    s["bertopic"] = topics
    s.to_parquet(ROOT / "data" / "discovery_sample.parquet", index=False)

    cards = {}
    for t in sorted(set(topics)):
        if t == -1:
            continue
        docs = s[s.bertopic == t].text.tolist()
        kw = ", ".join(w for w, _ in tm.get_topic(t)[:10])
        body = f"Keywords: {kw}\n\nPosts ({len(docs)}):\n" + "\n".join(f"- {d[:600]}" for d in docs[:25])
        cards[t] = llm.parse(SYS_CARD, body, ClusterCard, effort="medium").model_dump() | {"size": len(docs)}
        print(t, cards[t]["name"], len(docs))
        runlog.progress("3_discover", f"naming clusters ({len(cards)} done)", bertopic_clusters=len(set(topics)) - (1 if -1 in topics else 0),
                        cluster_names={str(k): f"{v['name']} ({v['size']})" for k, v in cards.items()})
    outliers = s[s.bertopic == -1].text.tolist()

    payload = json.dumps({"clusters": cards, "unclustered_examples": outliers[:40]}, ensure_ascii=False)
    book = llm.parse(SYS_BOOK, payload, Codebook, effort="high", max_tokens=8000)

    out = {"clusters": cards, "codebook": book.model_dump(), "sample_size": len(s),
           "n_clusters": len(cards), "n_outliers": len(outliers)}
    (ROOT / "data" / "codebook_draft.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    write_md(out)
    from . import runlog
    runlog.log("3_discover", {"sample_size": len(s), "sample_by_source": s.source.value_counts().to_dict(),
                              "bertopic_clusters": len(cards), "unclustered": len(outliers),
                              "cluster_names": {str(k): f"{v['name']} ({v['size']})" for k, v in cards.items()},
                              "draft_themes": [t["name"] for t in out["codebook"]["themes"]],
                              "model": llm.label().split(":")[0] + ":" + llm.MODEL_DISCOVERY},
               [{"source": f"cluster {k}: {v['name']}", "text": v["quote_1"]} for k, v in list(cards.items())[:6]])
    return out


def freeze():
    """After Aritra edits the draft: copy to codebook.json (if not already) and log what changed."""
    draft = json.loads((ROOT / "data" / "codebook_draft.json").read_text(encoding="utf-8"))
    p = ROOT / "data" / "codebook.json"
    if not p.exists():
        p.write_text(json.dumps(draft, indent=2, ensure_ascii=False), encoding="utf-8")
    final = json.loads(p.read_text(encoding="utf-8"))
    d = {t["id"]: t for t in draft["codebook"]["themes"]}
    f = {t["id"]: t for t in final["codebook"]["themes"]}
    changes = ([f"added: {f[i]['name']}" for i in f if i not in d]
               + [f"removed: {d[i]['name']}" for i in d if i not in f]
               + [f"renamed: {d[i]['name']} -> {f[i]['name']}" for i in f if i in d and f[i]["name"] != d[i]["name"]]
               + [f"redefined: {f[i]['name']}" for i in f if i in d and f[i]["definition"] != d[i]["definition"]]
               + [f"{k.replace('_', ' ')} changed: {f[i]['name']} ({d[i].get(k)} -> {f[i].get(k)})"
                  for i in f if i in d for k in ("driver_type", "severity_hint") if f[i].get(k) != d[i].get(k)]
               + [f"marked as untested hypothesis: {f[i]['name']}" for i in f if f[i].get("evidence") == "hypothesis"]
               + [f"quotes removed (not found in collected posts): {f[i]['name']}"
                  for i in f if i in d and not f[i].get("quote_1") and d[i].get("quote_1")])
    from . import runlog
    runlog.log("4_codebook", {"draft_themes": len(d), "final_themes": len(f), "human_edits": changes,
                              "themes": [t["name"] for t in final["codebook"]["themes"]]})
    print(f"codebook frozen: {len(f)} themes, {len(changes)} human edits")


def write_md(out: dict):
    L = ["# Draft codebook (for review)", "",
         f"Built from {out['sample_size']} sampled posts -> {out['n_clusters']} BERTopic clusters "
         f"({out['n_outliers']} posts unclustered) -> {len(out['codebook']['themes'])} themes.", "",
         "| # | Theme | Driver type | Severity | Definition | Not this |", "|---|---|---|---|---|---|"]
    for i, t in enumerate(out["codebook"]["themes"], 1):
        L.append(f"| {i} | **{t['name']}** | {t['driver_type']} | {t['severity_hint']} | {t['definition']} | {t['not_this']} |")
    L += ["", "## Example quotes", ""]
    for t in out["codebook"]["themes"]:
        L += [f"**{t['name']}**", f"> {t['quote_1']}", ">", f"> {t['quote_2']}", ""]
    L += ["## Notes from the model", "", out["codebook"]["notes"]]
    (ROOT / "data" / "codebook_draft.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    import sys
    freeze() if sys.argv[1:] == ["freeze"] else run()
