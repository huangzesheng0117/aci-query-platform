import psycopg2.extras
from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from aciquery.core.db import get_pg_conn

router = APIRouter(prefix="/api/audit")


@router.get("/recent")
def audit_recent(
    limit: int = Query(50, ge=1, le=500),
    path_prefix: str = Query(""),
    client_ip: str = Query(""),
):
    try:
        where = []
        params = []

        if path_prefix:
            where.append("path LIKE %s")
            params.append(path_prefix + "%")

        if client_ip:
            where.append("client_ip = %s")
            params.append(client_ip)

        where_sql = ""
        if where:
            where_sql = "WHERE " + " AND ".join(where)

        sql = f"""
            SELECT
                id,
                created_at,
                client_ip,
                method,
                path,
                query_params,
                status_code,
                duration_ms,
                user_agent,
                referer,
                error
            FROM audit_logs
            {where_sql}
            ORDER BY id DESC
            LIMIT %s
        """
        params.append(limit)

        conn = get_pg_conn(connect_timeout=5)
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        rows = cur.fetchall()
        cur.close()
        conn.close()

        return {
            "count": len(rows),
            "items": rows,
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.get("/stats")
def audit_stats():
    try:
        conn = get_pg_conn(connect_timeout=5)
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        cur.execute("""
            SELECT
                count(*) AS total_count,
                count(*) FILTER (WHERE status_code >= 400) AS error_count,
                round(avg(duration_ms)::numeric, 2) AS avg_duration_ms,
                max(duration_ms) AS max_duration_ms
            FROM audit_logs
        """)
        overall = cur.fetchone()

        cur.execute("""
            SELECT
                path,
                count(*) AS count,
                round(avg(duration_ms)::numeric, 2) AS avg_duration_ms,
                max(duration_ms) AS max_duration_ms
            FROM audit_logs
            GROUP BY path
            ORDER BY count DESC
            LIMIT 20
        """)
        by_path = cur.fetchall()

        cur.execute("""
            SELECT
                client_ip,
                count(*) AS count
            FROM audit_logs
            GROUP BY client_ip
            ORDER BY count DESC
            LIMIT 20
        """)
        by_client = cur.fetchall()

        cur.close()
        conn.close()

        return {
            "overall": overall,
            "by_path": by_path,
            "by_client": by_client,
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})
