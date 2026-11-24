"""Step 2: clean the raw items with pandas.

  raw/*.jsonl  ->  data/clean.parquet

What happens, in order (counts for each step go to data/clean_log.json for the Evidence Log):
  1. Normalise whitespace, strip URLs / emoji runs, unify quotes.
  2. Drop exact duplicates and near-duplicates (same text after lower-casing and
     removing punctuation) — Play Store has many copy-paste reviews.
  3. Spam / no-signal removal: promo links, referral codes, < 4 words with no rating,
     and repeated-character junk ("gooooood", "nice nice nice").
  4. Language tag: English / Hinglish (romanised Hindi) / Hindi (Devanagari) / other.
     Hinglish is NOT dropped. The LLM labelling step writes an English gloss
     (`text_en`) for it, so every later step reads one language.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

# Common romanised-Hindi function words. Two or more hits => Hinglish.
HINGLISH = set("""hai hain nahi nahin nhi kya kyu kyun bahut bohot bhai yaar accha acha achha
kaam karna karo kiya kar raha rahi wala wali mujhe mera meri hum humne aap aapka unka unke
toh bhi lekin par phir sab koi kuch abhi pehle baad paise paisa ghar ke ki ka se ko mein
diya liya gaya gayi aaya aayi bola boli bilkul ekdum bekar bakwas sahi""".split())

URL = re.compile(r"https?://\S+|www\.\S+")
EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002700-\U000027BF\U0001F000-\U0001F2FF]+")
REFERRAL = re.compile(r"\b(?:referral|refer code|use my code|promo code|coupon code)\b", re.I)
REPEAT = re.compile(r"(?:(.)\1{4,})")


EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?<![\d])(?:\+?91[\s-]?)?(?:[6-9]\d{2}[\s-]?\d{3}[\s-]?\d{4}|[6-9]\d{4}[\s-]\d{5})(?![\w])|(?<![\w])0\d{2,4}[\s-]?\d{6,8}(?![\w])")
HANDLE = re.compile(r"(?<![\w/])(?:@[\w.\-]{2,}|u/[\w-]{3,})")


def mask_pii(t: str) -> str:
    """Posts are published in the repo and quoted in the app, so contact details and handles are masked."""
    t = EMAIL.sub("[email]", t)
    t = PHONE.sub("[phone]", t)
    return HANDLE.sub("@user", t)


def norm(t: str) -> str:
    t = URL.sub(" ", str(t))
    t = EMOJI.sub(" ", t)
    t = t.replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", t).strip()


def key(t: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", t.lower()).strip()


def lang(t: str) -> str:
    if re.search(r"[ऀ-ॿ]", t):
        return "hindi"
    words = re.findall(r"[a-z]+", t.lower())
    if sum(w in HINGLISH for w in words) >= 2 and len(words) > 3:
        return "hinglish"
    if words and sum(c.isascii() for c in t) / max(len(t), 1) > 0.9:
        return "english"
    return "other"


def run() -> pd.DataFrame:
    from . import runlog
    runlog.start("2_clean", "de-duplicating and removing spam...")
    frames = [pd.read_json(p, lines=True) for p in sorted(RAW.glob("*.jsonl")) if p.stat().st_size]
    df = pd.concat(frames, ignore_index=True)
    log = {"raw_total": len(df), "raw_by_source": df.source.value_counts().to_dict()}

    df["text"] = df["text"].map(norm)
    pii = df["text"].map(lambda t: mask_pii(t) != t)
    log["masked_pii_posts"] = int(pii.sum())
    df["text"] = df["text"].map(mask_pii)
    # Reddit URLs carry the post title as a slug (which can hold a phone number); keep only the id.
    df["url"] = df["url"].astype("string").str.replace(r"(/comments/\w+)/[^/]+/", r"\1/_/", regex=True)
    if "source_detail" in df:
        df["source_detail"] = df["source_detail"].astype(str).str.replace(r"^r/(\w+)$", lambda m: "r/" + m.group(1).lower(), regex=True)
    df["key"] = df["text"].map(key)
    df = df[df.key.str.len() > 0]

    before = len(df)
    dup_examples = df[df.duplicated("key", keep="first")].head(3)
    df = df.drop_duplicates("id").drop_duplicates("key")
    log["dropped_duplicates"] = before - len(df)

    n_words = df.text.str.split().str.len()
    spam = (
        df.text.str.contains(REFERRAL)
        | (n_words < 4) & df.rating.isna()
        | df.text.map(lambda t: bool(REPEAT.search(t))) & (n_words < 6)
        | (df.key.str.split().map(lambda w: len(set(w)) / max(len(w), 1)) < 0.3) & (n_words > 5)
    )
    log["dropped_spam_or_no_signal"] = int(spam.sum())
    spam_examples = df[spam].head(3)
    df = df[~spam].copy()

    df["lang"] = df.text.map(lang)
    df["n_words"] = df.text.str.split().str.len()
    # Very short star reviews ("good", "worst app") still count for tone totals,
    # but carry no reason, so they are kept and flagged rather than sent to the LLM.
    df["low_info"] = df.n_words < 6
    df["kind"] = df.meta.map(lambda m: (m or {}).get("kind", "review"))
    df["date"] = pd.to_datetime(df["date"], errors="coerce", utc=True)

    log.update(clean_total=len(df), clean_by_source=df.source.value_counts().to_dict(),
               lang=df.lang.value_counts().to_dict(), low_info=int(df.low_info.sum()),
               for_labelling=int((~df.low_info).sum()))
    df.drop(columns=["key"]).to_parquet(ROOT / "data" / "clean.parquet", index=False)
    (ROOT / "data" / "clean_log.json").write_text(json.dumps(log, indent=2, default=str), encoding="utf-8")
    from . import runlog
    hing = df[df.lang == "hinglish"].head(2)
    runlog.log("2_clean", log,
               [dict(x, note="dropped: duplicate") for x in runlog.sample_rows(dup_examples, 2)]
               + [dict(x, note="dropped: spam / no signal") for x in runlog.sample_rows(spam_examples, 2)]
               + [dict(x, note="kept: Hinglish (translated at labelling)") for x in runlog.sample_rows(hing, 2)])
    print(json.dumps(log, indent=2, default=str))
    return df


if __name__ == "__main__":
    run()
