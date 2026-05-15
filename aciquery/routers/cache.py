from fastapi import APIRouter
from fastapi.responses import JSONResponse

from aciquery.core.cache import CACHE_KEY_PREFIX
from aciquery.core.config import settings
from aciquery.core.db import get_redis_client

router = APIRouter(prefix="/api/cache")


@router.get("/status")
def cache_status():
    try:
        r = get_redis_client()
        r.ping()

        apic_cache_count = 0
        for _ in r.scan_iter(match=f"{CACHE_KEY_PREFIX}:{settings.CACHE_VERSION}:*", count=500):
            apic_cache_count += 1

        hit = int(r.get("aciquery:cache:stats:hit") or 0)
        miss = int(r.get("aciquery:cache:stats:miss") or 0)
        total = hit + miss
        hit_rate = round((hit / total) * 100, 2) if total else 0

        return {
            "status": "ok",
            "cache_enabled": settings.CACHE_ENABLED,
            "redis_host": settings.REDIS_HOST,
            "redis_port": settings.REDIS_PORT,
            "redis_db": settings.REDIS_DB,
            "cache_version": settings.CACHE_VERSION,
            "apic_cache_key_count": apic_cache_count,
            "ttl": {
                "endpoint": settings.CACHE_TTL_ENDPOINT,
                "policy": settings.CACHE_TTL_POLICY,
                "default": settings.CACHE_TTL_DEFAULT,
            },
            "stats": {
                "hit": hit,
                "miss": miss,
                "total": total,
                "hit_rate_percent": hit_rate,
            },
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.post("/clear")
def cache_clear():
    try:
        r = get_redis_client()
        keys = list(r.scan_iter(match=f"{CACHE_KEY_PREFIX}:{settings.CACHE_VERSION}:*", count=1000))
        deleted = 0

        if keys:
            deleted = r.delete(*keys)

        return {
            "status": "ok",
            "deleted": deleted,
            "pattern": f"{CACHE_KEY_PREFIX}:{settings.CACHE_VERSION}:*",
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})
