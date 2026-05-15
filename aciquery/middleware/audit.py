import json
import time

from aciquery.core.db import get_pg_conn

AUDIT_EXCLUDE_PREFIXES = (
    "/api/audit",
)

AUDIT_SENSITIVE_KEYS = {
    "password",
    "passwd",
    "pwd",
    "token",
    "secret",
    "api_key",
    "apikey",
    "key",
}


def audit_should_log(path: str) -> bool:
    if not path.startswith("/api/"):
        return False

    for prefix in AUDIT_EXCLUDE_PREFIXES:
        if path.startswith(prefix):
            return False

    return True


def redact_query_params(params: dict) -> dict:
    cleaned = {}

    for key, value in params.items():
        key_lower = str(key).lower()

        if key_lower in AUDIT_SENSITIVE_KEYS or any(s in key_lower for s in AUDIT_SENSITIVE_KEYS):
            cleaned[key] = "***REDACTED***"
        else:
            cleaned[key] = value

    return cleaned


def get_client_ip_from_request(request) -> str:
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        return xff.split(",")[0].strip()

    if request.client:
        return request.client.host

    return ""


def write_audit_log(
    client_ip: str,
    method: str,
    path: str,
    query_params: dict,
    status_code: int,
    duration_ms: int,
    user_agent: str,
    referer: str,
    error: str = "",
):
    try:
        conn = get_pg_conn(connect_timeout=3)
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO audit_logs
            (client_ip, method, path, query_params, status_code, duration_ms, user_agent, referer, error)
            VALUES (%s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s)
            """,
            (
                client_ip,
                method,
                path,
                json.dumps(query_params, ensure_ascii=False),
                status_code,
                duration_ms,
                user_agent,
                referer,
                error[:1000] if error else "",
            ),
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception:
        pass


async def audit_log_middleware(request, call_next):
    start_ts = time.time()
    path = request.url.path
    status_code = 500
    error_message = ""

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    except Exception as e:
        error_message = str(e)
        raise
    finally:
        if audit_should_log(path):
            duration_ms = int((time.time() - start_ts) * 1000)
            query_params = redact_query_params(dict(request.query_params))
            write_audit_log(
                client_ip=get_client_ip_from_request(request),
                method=request.method,
                path=path,
                query_params=query_params,
                status_code=status_code,
                duration_ms=duration_ms,
                user_agent=request.headers.get("user-agent", ""),
                referer=request.headers.get("referer", ""),
                error=error_message,
            )
