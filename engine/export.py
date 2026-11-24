"""Publish the collected posts in the repo, one folder per source, so anyone can audit them.

  data/posts/<source>/posts.csv   one row per post that survived cleaning
  data/posts/README.md            counts per source and what each column means

Columns: id, source, where (app sort / subreddit / video id / file), date, rating, kind, lang, text, url.
No usernames or profile links are collected anywhere in the pipeline, so none are published.
Run after `python -m engine.clean`.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "posts"
FOLDER = {"play_store": "playstore", "app_store": "appstore", "reddit": "reddit", "youtube": "youtube",
          "trustpilot": "trustpilot", "investor_docs": "investor_docs"}


def run():
    df = pd.read_parquet(ROOT / "data" / "clean.parquet")
    df = df.rename(columns={"source_detail": "where"})
    df["date"] = pd.to_datetime(df["date"], errors="coerce", utc=True).dt.strftime("%Y-%m-%d")
    cols = ["id", "source", "where", "date", "rating", "kind", "lang", "text", "url"]
    lines = ["# Collected posts", "",
             "Public posts used by the discovery engine, after de-duplication and spam removal.",
             "No usernames or profile links are stored. Each row links to its public source page.", "",
             "| Source | Folder | Posts | Date range |", "|---|---|---|---|"]
    for src, g in df.groupby("source"):
        folder = OUT / FOLDER.get(src, src)
        folder.mkdir(parents=True, exist_ok=True)
        g.sort_values("date", ascending=False)[cols].to_csv(folder / "posts.csv", index=False)
        dr = f"{g.date.min()} to {g.date.max()}" if g.date.notna().any() else "n/a"
        lines.append(f"| {src} | [{folder.name}/]({folder.name}/posts.csv) | {len(g):,} | {dr} |")
    lines += ["", "Columns: `id` (stable hash), `source`, `where` (sort order / subreddit / video id / file),",
              "`date`, `rating` (stars, stores only), `kind` (review / uc_mention / who_do_i_call),",
              "`lang` (english / hinglish / hindi / other), `text`, `url`."]
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[5:]))


if __name__ == "__main__":
    run()
