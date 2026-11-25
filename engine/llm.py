"""One place that talks to the LLM. The provider is picked with environment variables.

  UC_LLM_PROVIDER = groq (default) | xai | anthropic
  groq       needs GROQ_API_KEY       labelling openai/gpt-oss-20b, discovery openai/gpt-oss-120b (api.groq.com)
  xai        needs XAI_API_KEY        default model grok-4-fast              (api.x.ai)
  anthropic  needs ANTHROPIC_API_KEY  default model claude-opus-5-5          (api.anthropic.com)
  UC_MODEL overrides the model name for whichever provider is active.

Groq and xAI both speak the OpenAI chat-completions protocol, so they share one code path.
Every call asks for JSON, then validates it against the schema; one retry on bad JSON.
"""
from __future__ import annotations

import json
import os
import random
import re
import time
from typing import Type

from pydantic import BaseModel, ValidationError

try:  # local runs keep keys in a gitignored .env file
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

PROVIDERS = {
    "groq": {"base_url": "https://api.groq.com/openai/v1", "key": "GROQ_API_KEY", "model": "openai/gpt-oss-20b",
             "model_discovery": "openai/gpt-oss-120b"},
    "xai": {"base_url": "https://api.x.ai/v1", "key": "XAI_API_KEY", "model": "grok-4-fast"},
    "anthropic": {"base_url": None, "key": "ANTHROPIC_API_KEY", "model": "claude-opus-5-5"},
}
PROVIDER = os.environ.get("UC_LLM_PROVIDER", "groq").lower()
MODEL = os.environ.get("UC_MODEL", PROVIDERS[PROVIDER]["model"])
# Theme discovery is ~25 calls, so it can afford the bigger model even on a free tier.
MODEL_DISCOVERY = os.environ.get("UC_MODEL_DISCOVERY", PROVIDERS[PROVIDER].get("model_discovery", MODEL))
_client = None


def _env(name: str) -> str:
    v = os.environ.get(name, "").strip()
    return "" if v in ("", "paste-here", "put-your-key-here") else v


def label() -> str:
    return f"{PROVIDER}:{MODEL}"


def client():
    global _client
    if _client is None:
        cfg = PROVIDERS[PROVIDER]
        if not _env(cfg["key"]):
            raise RuntimeError(f"{cfg['key']} is not set (provider '{PROVIDER}').")
        if PROVIDER == "anthropic":
            import anthropic
            _client = anthropic.Anthropic()
        else:
            from openai import OpenAI
            _client = OpenAI(base_url=cfg["base_url"], api_key=_env(cfg["key"]), max_retries=0)
    return _client


def _schema_hint(schema: dict) -> str:
    """Compact field list instead of a full JSON schema: saves ~40% of prompt tokens on free tiers."""
    props = schema.get("properties", {})
    if "$defs" in schema or any(v.get("type") in ("array", "object") for v in props.values()):
        return ("\n\nReply with ONE JSON object only, no prose, matching this JSON schema:\n"
                + json.dumps(schema, ensure_ascii=False))
    lines = []
    for k, v in props.items():
        t = "|".join(v["enum"]) if "enum" in v else v.get("type", "string")
        d = v.get("description", "")
        lines.append(f'"{k}": {t}' + (f"  // {d}" if d else ""))
    return "\n\nReply with ONE JSON object only, no prose, with exactly these keys:\n" + "\n".join(lines)


def _call(system: str, user: str, schema: dict, effort: str, max_tokens: int, model: str | None = None) -> str:
    c = client()
    if PROVIDER == "anthropic":
        r = c.messages.create(
            model=model or MODEL, max_tokens=max_tokens,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": _strict(schema)}},
        )
        if r.stop_reason == "refusal":
            raise RuntimeError("model declined")
        return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    r = c.chat.completions.create(
        model=model or MODEL, max_tokens=max_tokens, temperature=0,
        messages=[{"role": "system", "content": system + _schema_hint(schema)},
                  {"role": "user", "content": user}],
        response_format={"type": "json_object"},
        **({"extra_body": {"reasoning_effort": "low"}} if "gpt-oss" in (model or MODEL) else {}),
    )
    return r.choices[0].message.content


DAILY = re.compile(r"per day|tokens per day|requests per day|\bTPD\b|\bRPD\b|daily", re.I)


class DailyLimit(RuntimeError):
    """The provider's daily quota is used up. Stop and resume after `wait` seconds (0 = unknown)."""

    def __init__(self, msg: str, wait: float = 0):
        super().__init__(msg)
        self.wait = wait
        m = re.search(r"try again in ((?:\d+h)?(?:\d+m)?(?:[\d.]+s)?)", msg)
        self.retry_in = m.group(1) if m and m.group(1) else (f"{int(wait // 60)}m" if wait else "unknown")


def chat_json(system: str, user: str, schema: dict, effort: str = "low", max_tokens: int = 4000,
              validate: Type[BaseModel] | None = None, model: str | None = None) -> dict:
    """Call the model, return parsed JSON. Retries rate limits with backoff and bad JSON once."""
    last = None
    for attempt in range(8):
        try:
            out = json.loads(_call(system, user, schema, effort, max_tokens, model))
            if validate is not None:
                out = validate.model_validate(out).model_dump()
            else:
                _check_enums(out, schema)
            return out
        except (json.JSONDecodeError, ValidationError, ValueError) as e:
            last = e
            if attempt >= 1:
                break
        except Exception as e:  # noqa: BLE001  rate limits / transient errors
            last = e
            status = getattr(e, "status_code", None) or getattr(getattr(e, "response", None), "status_code", None)
            if type(e).__name__ in ("APIConnectionError", "APITimeoutError") and attempt < 3:
                time.sleep(2 ** attempt + random.random())  # brief network blip: retry a few times
                continue
            if status not in (408, 409, 429, 500, 502, 503, 504, 529):
                raise
            wait = float(getattr(getattr(e, "response", None), "headers", {}).get("retry-after", 0) or 0)
            if status == 429 and (wait > 120 or DAILY.search(str(e))):
                raise DailyLimit(str(e)[:300], wait) from e
            time.sleep(max(wait, min(60, 2 ** attempt)) + random.random())
    raise RuntimeError(f"LLM call failed: {last}")


def _strict(schema: dict) -> dict:
    """Anthropic structured outputs need additionalProperties=false and all fields required."""
    s = json.loads(json.dumps(schema))

    def walk(n):
        if isinstance(n, dict):
            if n.get("type") == "object":
                n["additionalProperties"] = False
                n["required"] = list(n.get("properties", {}))
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(s)
    return s


def _check_enums(out: dict, schema: dict):
    for k, spec in schema.get("properties", {}).items():
        if k not in out:
            raise ValueError(f"missing field {k}")
        if "enum" in spec and out[k] not in spec["enum"]:
            raise ValueError(f"{k}={out[k]!r} not in enum")


def parse(system: str, user: str, model_cls: Type[BaseModel], effort: str = "low", max_tokens: int = 16000):
    """Structured call returning a validated pydantic object (used by theme discovery)."""
    return model_cls.model_validate(chat_json(system, user, model_cls.model_json_schema(), effort, max_tokens,
                                              validate=model_cls, model=MODEL_DISCOVERY))
