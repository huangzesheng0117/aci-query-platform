from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from aciquery.clients.apic import apic_login_session
from aciquery.core.config import settings
from aciquery.core.db import get_pg_conn, get_redis_client

router = APIRouter()


@router.get("/health")
def health():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
    }


@router.get("/health/postgres")
def health_postgres():
    try:
        conn = get_pg_conn(connect_timeout=5)
        cur = conn.cursor()
        cur.execute("select version();")
        version = cur.fetchone()[0]
        cur.close()
        conn.close()
        return {"status": "ok", "postgres": version}
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.get("/health/redis")
def health_redis():
    try:
        r = get_redis_client(socket_timeout=5)
        pong = r.ping()
        return {"status": "ok", "redis_ping": pong}
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.get("/health/apic")
def health_apic(site: str = Query("SH8")):
    try:
        s = apic_login_session(site)
        return {
            "status": "ok",
            "site": getattr(s, "apic_site", site),
            "active_url": getattr(s, "apic_base_url", ""),
            "http_status": 200,
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})
