"""What the company says, next to what customers say.

Reads Urban Company's public shareholder letters and earnings-call transcripts (config/investor_urls.txt),
keeps the paragraphs about customers, repeat use, quality, supply and cancellations, and asks the AI which
of the 12 customer themes each paragraph speaks to and what the company says or does about it.

These are the company's words, not customers', so they are kept OUT of data/raw and the customer pipeline:
  data/company/paragraphs.jsonl   one row per kept paragraph (document, page text)
  data/company_view.json          per theme: how many paragraphs, and the company's statements with sources

Run:  python -m engine.company_view
"""
from __future__ import annotations

import hashlib
import io
import json
import re
from pathlib import Path

import requests

from . import llm

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "company"
URLS = ROOT / "config" / "investor_urls.txt"
KEEP = re.compile(r"repeat|retention|retain|cohort|re-?book|frequen|habit|loyal|customer|consumer|NPS|rating|quality|"
                  r"cancel|no-?show|reliab|trust|warrant|insur|claim|support|complain|partner supply|service partner|"
                  r"availability|insta ?help|native|price|pricing|transparen", re.I)
UA = {"User-Agent": "Mozilla/5.0 (uc-discovery-engine; public filings research)"}


def _doc_name(url: str) -> str:
    n = url.rsplit("/", 1)[-1].lower()
    q = re.search(r"q[1-4][\s_-]*fy\d{2}", n)
    kind = "Earnings call" if "transcript" in n else "Shareholder letter"
    if q:
        return f"{kind} {q.group(0).upper().replace('_', ' ').replace('-', ' ')}"
    d = re.search(r"_(\d{2})(\d{2})(\d{4})", n)
    if not d:
        return kind
    m, y = int(d.group(2)), int(d.group(3))  # results month -> fiscal quarter (Indian FY starts in April)
    q = {7: 1, 8: 1, 9: 1, 10: 2, 11: 2, 12: 2, 1: 3, 2: 3, 3: 3, 4: 4, 5: 4, 6: 4}[m]
    return f"{kind} Q{q} FY{(y + 1 if m >= 4 else y) % 100:02d}"


def _chunks(p: str, size: int = 900) -> list[str]:
    """Long blocks (whole transcript pages) are cut into ~900-character pieces on sentence ends."""
    if len(p) <= 1800:
        return [p]
    out, cur = [], ""
    for s in re.split(r"(?<=[.?!])\s+", p):
        if cur and len(cur) + len(s) > size:
            out.append(cur.strip())
            cur = ""
        cur += s + " "
    if cur.strip():
        out.append(cur.strip())
    return out


def fetch() -> list[dict]:
    from pypdf import PdfReader
    urls = [l.strip() for l in URLS.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    rows = []
    for u in urls:
        try:
            r = requests.get(u, headers=UA, timeout=90)
            r.raise_for_status()
            pages = [(pg.extract_text() or "") for pg in PdfReader(io.BytesIO(r.content)).pages]
        except Exception as e:  # noqa: BLE001
            print(f"[company] {u}: {e}")
            continue
        doc, kept = _doc_name(u), 0
        for pi, txt in enumerate(pages, 1):
            if txt.count("\n \n") > 20:  # some PDFs put every word on its own line: "word\n \nword", paras "\n \n \n"
                txt = re.sub(r"(\n \n){2,}\n?", "\n\n", txt).replace("\n \n", " ")
            for p in re.split(r"\n\s*\n|(?<=[.?!])\s*\n(?=[A-Z•\-])", txt):
                p = re.sub(r"\s+", " ", p).strip()
                for chunk in _chunks(p):
                    if len(chunk) >= 160 and KEEP.search(chunk):
                        rows.append({"id": f"{len(rows)}", "doc": doc, "page": pi, "url": u, "text": chunk})
                        kept += 1
        print(f"[company] {doc}: {len(pages)} pages, {kept} paragraphs kept")
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "paragraphs.jsonl").open("w", encoding="utf-8") as f:
        for r_ in rows:
            f.write(json.dumps(r_, ensure_ascii=False) + "\n")
    return rows


def run():
    rows = fetch()
    cb = json.loads((ROOT / "data" / "codebook.json").read_text(encoding="utf-8"))["codebook"]["themes"]
    themes = {t["id"]: t["name"] for t in cb}
    sysp = ("You read paragraphs from Urban Company's shareholder letters and earnings-call transcripts. "
            "For each paragraph decide which ONE customer theme it speaks to most directly (or 'none' if it is about "
            "finance, the stock, hiring, or anything not about the customer experience). Then write what the company "
            "SAYS or DOES about that theme in one plain sentence (max 30 words), keeping any number it gives. "
            "Never invent facts that are not in the paragraph.\nThemes:\n"
            + "\n".join(f"- {k}: {v}" for k, v in themes.items() if k != "other")
            + "\n- repeat_and_retention: the company talks about repeat use, retention, cohorts or frequency\n- none")
    ids = list(themes) + ["repeat_and_retention", "none"]
    schema = {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {
        "id": {"type": "string"}, "theme": {"type": "string", "enum": ids},
        "says": {"type": "string"}, "has_number": {"type": "boolean"}}, "required": ["id", "theme", "says", "has_number"]}}},
        "required": ["items"]}
    # Cache every tagged paragraph so a crash or a daily limit never loses work; re-runs skip what is done.
    cache = OUT / "tags.jsonl"
    key = lambda r: hashlib.sha1(f"{r['url']}#{r['page']}#{r['text']}".encode()).hexdigest()[:16]  # noqa: E731
    done = {}
    if cache.exists():
        for line in cache.read_text(encoding="utf-8").splitlines():
            d = json.loads(line)
            done[d["key"]] = d
    out = {r["id"]: done[key(r)] for r in rows if key(r) in done}
    todo = [r for r in rows if r["id"] not in out]
    print(f"[company] {len(out)} paragraphs already tagged, {len(todo)} to go")

    def tag(grp):
        body = "\n\n".join(f"[{r['id']}] ({r['doc']}, p.{r['page']}) {r['text'][:1500]}" for r in grp)
        res = llm.chat_json(sysp, body, schema, max_tokens=2500)
        return {it["id"]: it for it in res.get("items", []) if it.get("id") in {r["id"] for r in grp}}

    with cache.open("a", encoding="utf-8") as f:
        for i in range(0, len(todo), 8):
            grp = todo[i:i + 8]
            try:
                got = tag(grp)
            except llm.DailyLimit as e:
                print(f"[company] Groq daily limit reached; retry in {e.retry_in}. {len(out)} tagged so far (saved).")
                break
            except Exception as e:  # noqa: BLE001  e.g. the model returned JSON that failed validation
                print(f"[company] batch failed ({str(e)[:80]}); retrying one paragraph at a time")
                got = {}
                for r in grp:
                    try:
                        got.update(tag([r]))
                    except llm.DailyLimit:
                        raise
                    except Exception as e2:  # noqa: BLE001
                        print(f"[company] skipped paragraph {r['id']}: {str(e2)[:80]}")
            for r in grp:
                if r["id"] in got:
                    out[r["id"]] = got[r["id"]]
                    f.write(json.dumps({**got[r["id"]], "key": key(r)}, ensure_ascii=False) + "\n")
            f.flush()
            print(f"[company] tagged {len(out)}/{len(rows)}")
    by, seen = {}, set()
    for r in rows:
        t = out.get(r["id"])
        if not t or t["theme"] == "none" or (t["theme"], t["says"].strip().lower()) in seen:
            continue
        seen.add((t["theme"], t["says"].strip().lower()))
        by.setdefault(t["theme"], []).append({"says": t["says"], "number": bool(t["has_number"]), "doc": r["doc"],
                                               "page": r["page"], "url": r["url"], "quote": r["text"][:400]})
    covered = sorted({r["doc"] for r in rows if r["id"] in out})
    view = {"docs": covered, "pending_docs": sorted({r["doc"] for r in rows} - set(covered)),
            "paragraphs": sum(r["id"] in out for r in rows), "found": len(rows), "tagged": len(out),
            "on_customer_themes": sum(len(v) for v in by.values()),
            "themes": {k: {"name": themes.get(k, "Repeat use and retention"), "n": len(v),
                           "items": sorted(v, key=lambda x: -x["number"])[:6]} for k, v in
                       sorted(by.items(), key=lambda kv: -len(kv[1]))}}
    (ROOT / "data" / "company_view.json").write_text(json.dumps(view, indent=2, ensure_ascii=False), encoding="utf-8")
    from . import runlog
    runlog.log("1b_company", {"documents": len(view["docs"]), "paragraphs": len(rows),
                              "on_customer_themes": view["on_customer_themes"],
                              "by_theme": {k: v["n"] for k, v in view["themes"].items()}})
    print(json.dumps({k: view[k] for k in ("docs", "paragraphs", "tagged", "on_customer_themes")}, indent=2))
    print({k: v["n"] for k, v in view["themes"].items()})


if __name__ == "__main__":
    run()
