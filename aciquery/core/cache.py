import hashlib
import json

from aciquery.core.config import settings
from aciquery.core.db import get_redis_client

CACHE_KEY_PREFIX = "aciquery:apic_get"


def stable_json_dumps(obj) -> str:
    return json.dumps(obj or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def build_apic_cache_key(api_path: str, params) -> str:
    raw = stable_json_dumps({
        "version": settings.CACHE_VERSION,
        "api_path": api_path,
        "params": params or {},
    })
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"{CACHE_KEY_PREFIX}:{settings.CACHE_VERSION}:{digest}"


def cache_ttl_for_apic_get(api_path: str, params) -> int:
    raw = f"{api_path} {stable_json_dumps(params)}"

    if "fvCEp" in raw or "fvIp" in raw:
        return settings.CACHE_TTL_ENDPOINT

    policy_keywords = [
        "vzBrCP",
        "vzFilter",
        "vzEntry",
        "fvAEPg",
        "fvBD",
        "fvSubnet",
        "fvRsCons",
        "fvRsProv",
        "vzRsAnyToCons",
        "vzRsAnyToProv",
    ]

    if any(keyword in raw for keyword in policy_keywords):
        return settings.CACHE_TTL_POLICY

    return settings.CACHE_TTL_DEFAULT


def cache_get_json(cache_key: str):
    if not settings.CACHE_ENABLED:
        return None

    try:
        r = get_redis_client()
        raw = r.get(cache_key)
        if raw:
            r.incr("aciquery:cache:stats:hit")
            return json.loads(raw)
        r.incr("aciquery:cache:stats:miss")
        return None
    except Exception:
        return None


def cache_set_json(cache_key: str, data, ttl: int):
    if not settings.CACHE_ENABLED:
        return

    try:
        r = get_redis_client()
        r.setex(cache_key, ttl, json.dumps(data, ensure_ascii=False))
    except Exception:
        pass
