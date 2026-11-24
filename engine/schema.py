"""The structured label every post gets. Shared by batch labelling and the live demo box."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CATEGORIES = ["cleaning", "ac_appliance_repair", "plumbing", "electrical", "carpentry", "salon_women",
              "salon_men", "spa_massage", "pest_control", "painting", "water_purifier", "home_other",
              "instahelp", "multiple", "app_general", "unknown"]
TIMING = ["routine_recurring", "seasonal", "life_event", "breakdown_urgent", "unknown"]
REPEAT = ["returned", "didnt_return", "unknown"]
ALTERNATIVES = ["local_provider", "neighbour_referral", "whatsapp_society_group", "family_friend", "diy",
                "direct_to_same_professional", "other_platform", "none", "unknown"]
HOUSEHOLD = ["family_with_kids", "couple", "single_working", "elderly", "flatmates", "landlord_or_owner", "unknown"]
FOUND_VIA = ["word_of_mouth", "ads_or_social", "search", "already_user", "other", "unknown"]
METRIC_STEP = ["need_arises", "uc_considered", "uc_chosen", "completed", "unknown"]


def codebook() -> list[dict]:
    p = ROOT / "data" / "codebook.json"
    if not p.exists():
        p = ROOT / "data" / "codebook_draft.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    return d["codebook"]["themes"] if "codebook" in d else d["themes"]


def schema(theme_ids: list[str]) -> dict:
    def enum(vals, desc=""):
        return {"type": "string", "enum": vals, "description": desc}

    props = {
        "relevant": {"type": "boolean", "description": "About UC or a home/beauty service need in India"},
        "text_en": {"type": "string", "description": "Faithful English rendering (translate Hinglish/Hindi; else copy, max 60 words)"},
        "theme": enum(theme_ids, "Single best codebook theme"),
        "category": enum(CATEGORIES),
        "expectation_after": {"type": "string", "description": "What they expected to happen after the service (warranty, follow-up, result lasting...), or 'unknown'"},
        "trigger_timing": enum(TIMING, "What makes the need arise"),
        "repeat_signal": enum(REPEAT, "Did they book UC again (or say they will keep using it) vs. say they stopped/won't"),
        "alternative_used": enum(ALTERNATIVES, "What they used instead of / besides UC"),
        "reason_own_words": {"type": "string", "description": "The reason in the poster's own words, <= 25 words, quoted or close paraphrase"},
        "city": {"type": "string", "description": "Indian city if stated or clear from the subreddit, else 'unknown'"},
        "household_type": enum(HOUSEHOLD),
        "found_uc_via": enum(FOUND_VIA),
        "metric_step": enum(METRIC_STEP, "Furthest step of the journey this post reaches"),
        "severity": {"type": "integer", "description": "1 = mild/annoyance, 2 = would make someone hesitate to rebook, 3 = makes someone stop or switch"},
    }
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def system_prompt(themes: list[dict]) -> str:
    book = "\n".join(f"- {t['id']}: {t['name']}. {t['definition']} Not this: {t.get('not_this', '')}" for t in themes)
    return f"""You label public posts for a product case study on Urban Company (UC), India's home-services app.
Goal metric: share of customers who complete another booking within 90 days of a completed booking in a core
category (InstaHelp excluded). Label each post with the JSON schema provided.

Rules:
- Use only what the post says. If a field is not stated or strongly implied, use 'unknown'. Do not guess city
  from language; the subreddit counts as a city signal only for city subs.
- repeat_signal: 'returned' if they booked UC more than once or say they keep using it; 'didnt_return' if they
  say they stopped, uninstalled, switched, or 'never again'; otherwise 'unknown'. A 1-star review alone is NOT
  didnt_return unless it says so.
- Posts asking 'who do I call / any recommendation for a plumber' are need posts: metric_step = need_arises or
  uc_considered (if UC is mentioned as an option), and alternative_used = what the replies or poster lean to.
- Pick the single best theme. Use 'other' only if nothing fits.

Codebook:
{book}"""
