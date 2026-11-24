"""Every pipeline stage records what it did here, so the dashboard's walkthrough shows the real run.

data/run_log.json = {stage: {"at": utc time, "stats": {...}, "samples": [{"text":..., "note":...}, ...]}}
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "data" / "run_log.json"


def _save(d: dict) -> None:
    tmp = P.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    tmp.replace(P)  # atomic, so the live dashboard never reads a half-written file


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def start(stage: str, note: str = "") -> None:
    d = read()
    d[stage] = {"status": "running", "at": _now(), "stats": d.get(stage, {}).get("stats", {}) if note == "keep" else {},
                "samples": [], "note": "" if note == "keep" else note}
    _save(d)


def progress(stage: str, note: str, status: str = "running", **stats) -> None:
    d = read()
    e = d.setdefault(stage, {"status": status, "stats": {}, "samples": []})
    e.update(status=status, at=_now(), note=note)
    e.setdefault("stats", {}).update(stats)
    _save(d)


def log(stage: str, stats: dict, samples: list[dict] | None = None, status: str = "done") -> None:
    d = read()
    d[stage] = {"status": status, "at": _now(), "stats": stats, "samples": (samples or [])[:6], "note": ""}
    _save(d)


def read() -> dict:
    try:
        return json.loads(P.read_text(encoding="utf-8")) if P.exists() else {}
    except json.JSONDecodeError:
        return {}


def sample_rows(df, n=3, note_col=None, cols=("source", "text")) -> list[dict]:
    out = []
    for r in df.head(n).itertuples():
        item = {c: (str(getattr(r, c))[:300] if hasattr(r, c) else None) for c in cols}
        if note_col and hasattr(r, note_col):
            item["note"] = str(getattr(r, note_col))
        out.append(item)
    return out
