"""Step 1: collect PUBLIC feedback about Urban Company and home-service needs.

Sources (all public, no login):
  - Google Play reviews        (google-play-scraper)
  - Apple App Store reviews    (public iTunes RSS, India storefront)
  - Reddit                     (public .json endpoints, Indian city/household subs)
  - YouTube comments           (youtube-comment-downloader on home-service videos)
  - Trustpilot                 (only if robots.txt allows the review pages)
  - UC investor documents      (shareholder letters / earnings-call PDFs, by URL)

Every item is written to data/raw/<source>.jsonl with the same fields:
  id, source, source_detail, text, rating, date, url, meta
Run:  python -m engine.collect --all
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import time
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path

import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

UA = "Mozilla/5.0 (X11; Linux x86_64) research-script (PM case study, public data only)"
S = requests.Session()
S.headers["User-Agent"] = UA

PLAY_APP_ID = "com.urbanclap.urbanclap"
UC_TERMS = ["urban company", "urbancompany", "urbanclap", "urban clap"]

# "Who do I call?" searches. These find people with a home-service need who may
# never mention UC: the proxy for silent churners and their alternatives.
NEED_QUERIES = [
    "recommend plumber", "recommend electrician", "good carpenter", "maid recommendation",
    "cook recommendation", "AC service recommendation", "AC repair", "pest control recommendation",
    "deep cleaning service", "salon at home", "beautician at home", "RO service",
    "washing machine repair", "painter recommendation", "sofa cleaning", "massage at home",
]
REDDIT_SUBS = ["bangalore", "delhi", "mumbai", "india", "pune", "hyderabad", "chennai",
               "gurgaon", "noida", "kolkata", "IndianHomeowners", "indiasocial"]

YOUTUBE_QUERIES = ["urban company review", "urban company experience", "urban company AC service",
                   "urban company salon at home review", "urban company cleaning review",
                   "urbanclap review"]


def _id(*parts) -> str:
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:16]


def _write(source: str, rows: list[dict]) -> None:
    out = RAW / f"{source}.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    by_where: dict[str, int] = {}
    for r in rows:
        by_where[r["source_detail"]] = by_where.get(r["source_detail"], 0) + 1
    print(f"[{source}] collected {len(rows)} items -> {out.relative_to(ROOT)}")
    for w, n in sorted(by_where.items(), key=lambda x: -x[1]):
        print(f"    {w}: {n}")
    log_p = ROOT / "data" / "collection_log.json"
    log = json.loads(log_p.read_text(encoding="utf-8")) if log_p.exists() else {}
    log[source] = {"collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "items": len(rows), "by_where": by_where}
    log_p.write_text(json.dumps(log, indent=2), encoding="utf-8")
    from . import runlog
    runlog.progress("1_collect", f"finished {source}", by_source={k: v["items"] for k, v in log.items()},
                    by_where={k: v["by_where"] for k, v in log.items()}, total=sum(v["items"] for v in log.values()))


def _row(source, detail, text, rating=None, date=None, url=None, **meta):
    return {"id": _id(source, detail, text[:200]), "source": source, "source_detail": detail,
            "text": text, "rating": rating, "date": date, "url": url, "meta": meta}


# ---------------------------------------------------------------- Play Store
def play(n: int = 2500) -> list[dict]:
    from google_play_scraper import Sort, reviews

    rows, token = [], None
    # Mix newest and "most relevant" so we are not only seeing this week's mood.
    for sort in (Sort.NEWEST, Sort.MOST_RELEVANT):
        got, token = 0, None
        while got < n // 2:
            batch, token = reviews(PLAY_APP_ID, lang="en", country="in", sort=sort,
                                   count=200, continuation_token=token)
            if not batch:
                break
            for r in batch:
                if not r.get("content"):
                    continue
                rows.append(_row("play_store", sort.name.lower(), r["content"], r.get("score"),
                                 r.get("at"), f"https://play.google.com/store/apps/details?id={PLAY_APP_ID}",
                                 thumbs=r.get("thumbsUpCount"), app_version=r.get("reviewCreatedVersion"),
                                 reply=bool(r.get("replyContent"))))
            got += len(batch)
            if token is None or getattr(token, "token", None) is None:
                break
            time.sleep(1)
    _write("play_store", rows)
    return rows


# ---------------------------------------------------------------- App Store
def app_store(max_pages: int = 10) -> list[dict]:
    lk = S.get("https://itunes.apple.com/search",
               params={"term": "urban company", "country": "in", "entity": "software", "limit": 5},
               timeout=30).json()
    app = next((a for a in lk.get("results", []) if "urban" in a.get("trackName", "").lower()), None)
    if not app:
        print("[app_store] app not found")
        return []
    app_id = app["trackId"]
    rows = []
    for sort in ("mostrecent", "mosthelpful"):
        for p in range(1, max_pages + 1):
            u = f"https://itunes.apple.com/in/rss/customerreviews/page={p}/id={app_id}/sortby={sort}/json"
            r = S.get(u, timeout=30)
            if r.status_code != 200:
                break
            entries = r.json().get("feed", {}).get("entry", [])
            if isinstance(entries, dict):
                entries = [entries]
            entries = [e for e in entries if "im:rating" in e]
            if not entries:
                break
            for e in entries:
                text = (e.get("title", {}).get("label", "") + ". " + e.get("content", {}).get("label", "")).strip()
                rows.append(_row("app_store", sort, text, int(e["im:rating"]["label"]),
                                 e.get("updated", {}).get("label"), app.get("trackViewUrl")))
            time.sleep(1)
    _write("app_store", rows)
    return rows


# ---------------------------------------------------------------- Reddit
def _reddit_get(url, params=None):
    for attempt in range(4):
        r = S.get(url, params=params, timeout=30)
        if r.status_code == 429:
            time.sleep(10 * (attempt + 1))
            continue
        if r.status_code == 403:
            raise PermissionError("reddit blocks anonymous requests")
        r.raise_for_status()
        return r.json()
    return {}


def _reddit_praw():
    import os
    import praw
    return praw.Reddit(client_id=os.environ["REDDIT_CLIENT_ID"], client_secret=os.environ["REDDIT_CLIENT_SECRET"],
                       user_agent=os.environ.get("REDDIT_USER_AGENT", "uc-case-study/0.1 (read-only research)"))


def reddit_via_api(per_query: int = 50, comments_for_top: int = 60) -> list[dict]:
    """Same output as reddit(), through Reddit's official read-only API (needs a free 'script' app)."""
    rd = _reddit_praw()
    rows, posts = [], {}
    jobs = [(sub, q, "uc_mention") for sub in REDDIT_SUBS for q in ('"urban company"', "urbanclap")]
    jobs += [(sub, q, "who_do_i_call") for sub in REDDIT_SUBS[:6] for q in NEED_QUERIES]
    for sub, q, kind in jobs:
        try:
            for p in rd.subreddit(sub).search(q, sort="relevance", time_filter="all", limit=per_query):
                if p.id in posts:
                    continue
                posts[p.id] = (p, kind)
                rows.append(_row("reddit", f"r/{sub}", (p.title + "\n" + (p.selftext or "")).strip(), None,
                                 datetime.fromtimestamp(p.created_utc, tz=timezone.utc),
                                 "https://www.reddit.com" + p.permalink, kind=kind, query=q, score=p.score,
                                 n_comments=p.num_comments, is_post=True, subreddit=sub))
        except Exception as e:  # noqa: BLE001
            print(f"[reddit-api] {sub} {q}: {e}")
    for p, kind in sorted(posts.values(), key=lambda x: -x[0].num_comments)[:comments_for_top]:
        p.comments.replace_more(limit=0)
        for c in p.comments.list()[:30]:
            if c.body in ("[deleted]", "[removed]"):
                continue
            rows.append(_row("reddit", f"r/{p.subreddit.display_name}", c.body, None,
                             datetime.fromtimestamp(c.created_utc, tz=timezone.utc),
                             "https://www.reddit.com" + c.permalink, kind=kind, parent_title=p.title,
                             score=c.score, is_post=False, subreddit=p.subreddit.display_name))
    _write("reddit", rows)
    return rows


def _reddit_comments(permalink: str, limit: int = 30) -> list[dict]:
    data = _reddit_get(f"https://www.reddit.com{permalink}.json", {"limit": limit, "depth": 2})
    out = []
    if isinstance(data, list) and len(data) > 1:
        stack = list(data[1]["data"]["children"])
        while stack:
            c = stack.pop()
            if c.get("kind") != "t1":
                continue
            d = c["data"]
            if d.get("body") and d["body"] not in ("[deleted]", "[removed]"):
                out.append(d)
            rep = d.get("replies")
            if isinstance(rep, dict):
                stack.extend(rep["data"]["children"])
    return out[:limit]


ARCTIC = "https://arctic-shift.photon-reddit.com/api"


def _arctic(path: str, params: dict) -> list[dict]:
    # Arctic Shift answers 422 {"error": "Timeout. Maybe slow down a bit"} when it is
    # overloaded or we go too fast; treat that like 429 and back off, not as a bad request.
    last = None
    for attempt in range(6):
        try:
            r = S.get(f"{ARCTIC}/{path}", params=params, timeout=90)
        except requests.RequestException as e:
            last = e
            time.sleep(10 * (attempt + 1))
            continue
        retryable = r.status_code in (429, 500, 502, 503, 504) or (
            r.status_code == 422 and "slow down" in r.text.lower())
        if retryable:
            last = f"{r.status_code} {r.text[:80]}"
            time.sleep(10 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json().get("data") or []
    raise RuntimeError(f"gave up after retries: {last}")


def reddit_archive(per_query: int = 100, comments_for_top: int = 80) -> list[dict]:
    """Public Reddit posts and comments via the Arctic Shift archive (no key needed).
    Used because Reddit refuses anonymous requests and its API would not issue an app.
    Finds: (a) posts and comments mentioning UC in Indian city/household subs,
           (b) 'who do I call?' posts, plus the comments under the busiest threads."""
    rows, posts = [], {}

    def add_post(d, sub, q, kind):
        if d["id"] in posts:
            return
        text = (d.get("title", "") + "\n" + (d.get("selftext") or "")).strip()
        if d.get("selftext") in ("[deleted]", "[removed]"):
            text = d.get("title", "")
        posts[d["id"]] = (d, kind)
        rows.append(_row("reddit", f"r/{sub}", text, None, datetime.fromtimestamp(d["created_utc"], tz=timezone.utc),
                         "https://www.reddit.com" + d.get("permalink", f"/comments/{d['id']}"), kind=kind, query=q,
                         score=d.get("score"), n_comments=d.get("num_comments"), is_post=True, subreddit=sub,
                         via="arctic_shift"))

    def add_comment(c, sub, kind, parent_title=None, q=None):
        body = c.get("body") or ""
        if body in ("[deleted]", "[removed]") or not body.strip():
            return
        link = c.get("link_id", "").replace("t3_", "")
        rows.append(_row("reddit", f"r/{sub}", body, None, datetime.fromtimestamp(c["created_utc"], tz=timezone.utc),
                         f"https://www.reddit.com/r/{sub}/comments/{link}/_/{c['id']}/", kind=kind, query=q,
                         parent_title=parent_title, score=c.get("score"), is_post=False, subreddit=sub,
                         via="arctic_shift"))

    for sub in REDDIT_SUBS:
        for q in UC_TERMS[:3]:
            try:
                for d in _arctic("posts/search", {"subreddit": sub, "query": q, "limit": per_query}):
                    add_post(d, sub, q, "uc_mention")
                for c in _arctic("comments/search", {"subreddit": sub, "body": q, "limit": per_query}):
                    add_comment(c, sub, "uc_mention", q=q)
            except Exception as e:  # noqa: BLE001
                print(f"[reddit-archive] {sub} {q}: {e}")
            time.sleep(3)  # be gentle: the archive rate-limits
    for sub in REDDIT_SUBS[:8]:
        for q in NEED_QUERIES:
            try:
                for d in _arctic("posts/search", {"subreddit": sub, "query": q, "limit": 50}):
                    add_post(d, sub, q, "who_do_i_call")
            except Exception as e:  # noqa: BLE001
                print(f"[reddit-archive] {sub} {q}: {e}")
            time.sleep(3)  # be gentle: the archive rate-limits
    # Replies are where people name what they use instead ("I just call my society's plumber").
    busiest = sorted(posts.values(), key=lambda x: -(x[0].get("num_comments") or 0))[:comments_for_top]
    for d, kind in busiest:
        try:
            for c in _arctic("comments/search", {"link_id": d["id"], "limit": 40}):
                add_comment(c, d.get("subreddit", ""), kind, parent_title=d.get("title"))
        except Exception as e:  # noqa: BLE001
            print(f"[reddit-archive] comments {d['id']}: {e}")
        time.sleep(3)  # be gentle: the archive rate-limits
    _write("reddit", rows)
    return rows


def reddit(per_query: int = 50, comments_for_top: int = 60) -> list[dict]:
    import os
    if os.environ.get("REDDIT_CLIENT_ID", "paste-here") not in ("", "paste-here"):
        return reddit_via_api(per_query, comments_for_top)
    rows, seen_posts = [], {}
    jobs = [(sub, q, "uc_mention") for sub in REDDIT_SUBS for q in ('"urban company"', "urbanclap")]
    jobs += [(sub, q, "who_do_i_call") for sub in REDDIT_SUBS[:6] for q in NEED_QUERIES]
    for sub, q, kind in jobs:
        try:
            data = _reddit_get(f"https://www.reddit.com/r/{sub}/search.json",
                               {"q": q, "restrict_sr": 1, "sort": "relevance", "t": "all", "limit": per_query})
        except PermissionError:
            print("[reddit] anonymous access refused (403); using the Arctic Shift public archive instead.")
            return reddit_archive()
        except Exception as e:  # noqa: BLE001
            print(f"[reddit] {sub} {q}: {e}")
            continue
        for ch in data.get("data", {}).get("children", []):
            d = ch["data"]
            if d["id"] in seen_posts:
                continue
            text = (d.get("title", "") + "\n" + (d.get("selftext") or "")).strip()
            seen_posts[d["id"]] = (d, kind)
            rows.append(_row("reddit", f"r/{sub}", text, None,
                             datetime.fromtimestamp(d["created_utc"], tz=timezone.utc),
                             "https://www.reddit.com" + d["permalink"], kind=kind, query=q,
                             score=d.get("score"), n_comments=d.get("num_comments"), is_post=True,
                             subreddit=sub))
        time.sleep(2.5)
    # Comments carry most of the "I stopped using UC, now I call my local guy" signal.
    ranked = sorted(seen_posts.values(), key=lambda x: -(x[0].get("num_comments") or 0))
    for d, kind in ranked[:comments_for_top]:
        try:
            for c in _reddit_comments(d["permalink"]):
                rows.append(_row("reddit", f"r/{d['subreddit']}", c["body"], None,
                                 datetime.fromtimestamp(c["created_utc"], tz=timezone.utc),
                                 "https://www.reddit.com" + c.get("permalink", d["permalink"]),
                                 kind=kind, parent_title=d.get("title"), score=c.get("score"),
                                 is_post=False, subreddit=d["subreddit"]))
        except Exception as e:  # noqa: BLE001
            print(f"[reddit] comments {d['id']}: {e}")
        time.sleep(2.5)
    _write("reddit", rows)
    return rows


# ---------------------------------------------------------------- YouTube
def youtube(videos_per_query: int = 6, comments_per_video: int = 120) -> list[dict]:
    from youtube_comment_downloader import SORT_BY_POPULAR, YoutubeCommentDownloader

    dl = YoutubeCommentDownloader()
    vids = {}
    for q in YOUTUBE_QUERIES:
        html = S.get("https://www.youtube.com/results", params={"search_query": q}, timeout=30).text
        for vid in dict.fromkeys(re.findall(r'"videoId":"([\w-]{11})"', html)):
            vids.setdefault(vid, q)
            if sum(1 for v in vids.values() if v == q) >= videos_per_query:
                break
        time.sleep(1)
    rows = []
    for vid, q in vids.items():
        try:
            for i, c in enumerate(dl.get_comments_from_url(f"https://www.youtube.com/watch?v={vid}",
                                                          sort_by=SORT_BY_POPULAR)):
                if i >= comments_per_video:
                    break
                rows.append(_row("youtube", vid, c["text"], None, c.get("time"),
                                 f"https://www.youtube.com/watch?v={vid}", query=q, votes=c.get("votes")))
        except Exception as e:  # noqa: BLE001
            print(f"[youtube] {vid}: {e}")
    _write("youtube", rows)
    return rows


# ---------------------------------------------------------------- Trustpilot
def trustpilot(pages: int = 10) -> list[dict]:
    base = "https://www.trustpilot.com"
    path = "/review/urbancompany.com"
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(base + "/robots.txt")
    try:
        rp.read()
    except Exception as e:  # noqa: BLE001
        print(f"[trustpilot] robots.txt unreadable ({e}); skipping")
        return []
    if not rp.can_fetch(UA, base + path):
        print("[trustpilot] robots.txt disallows review pages; skipping (logged in Evidence Log)")
        return []
    rows = []
    for p in range(1, pages + 1):
        html = S.get(base + path, params={"page": p}, timeout=30).text
        m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
        if not m:
            break
        revs = json.loads(m.group(1)).get("props", {}).get("pageProps", {}).get("reviews", [])
        if not revs:
            break
        for r in revs:
            text = f"{r.get('title', '')}. {r.get('text', '')}".strip()
            rows.append(_row("trustpilot", "urbancompany.com", text, r.get("rating"),
                             r.get("dates", {}).get("publishedDate"), base + path))
        time.sleep(2)
    _write("trustpilot", rows)
    return rows


# ---------------------------------------------------------------- Investor docs
def investor_docs(urls: list[str]) -> list[dict]:
    """Shareholder letters / call transcripts. Split into paragraphs so each is one item."""
    from pypdf import PdfReader

    rows = []
    for u in urls:
        try:
            b = S.get(u, timeout=60).content
            text = "\n".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(b)).pages)
        except Exception as e:  # noqa: BLE001
            print(f"[investor] {u}: {e}")
            continue
        paras = [p.strip() for p in re.split(r"\n\s*\n|(?<=\.)\n", text) if len(p.strip()) > 200]
        keep = [p for p in paras if re.search(
            r"repeat|retention|cohort|re-?book|frequency|customer|NPS|quality|rating|habit|insta", p, re.I)]
        for i, p in enumerate(keep):
            rows.append(_row("investor_docs", u.rsplit("/", 1)[-1], re.sub(r"\s+", " ", p), None, None, u,
                             para=i))
    _write("investor_docs", rows)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--investor-urls", default=str(ROOT / "config" / "investor_urls.txt"))
    a = ap.parse_args()
    todo = ["play", "app_store", "reddit", "youtube", "trustpilot", "investor"] if a.all else a.only
    from . import runlog
    for name in todo:
        runlog.progress("1_collect", f"collecting {name}...")
        try:
            if name == "investor":
                p = Path(a.investor_urls)
                urls = [l.strip() for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")] \
                    if p.exists() else []
                investor_docs(urls)
            else:
                globals()[name]()
        except Exception as e:  # noqa: BLE001
            print(f"[{name}] FAILED: {e}")
    cur = runlog.read().get("1_collect", {})
    runlog.log("1_collect", cur.get("stats", {}), cur.get("samples"))


if __name__ == "__main__":
    main()
