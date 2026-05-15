import psycopg2
import redis

from aciquery.core.config import settings


def get_pg_conn(connect_timeout=5):
    return psycopg2.connect(
        host=settings.POSTGRES_HOST,
        port=settings.POSTGRES_PORT,
        dbname=settings.POSTGRES_DB,
        user=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
        connect_timeout=connect_timeout,
    )


def get_redis_client(socket_timeout=2):
    return redis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        password=settings.REDIS_PASSWORD,
        db=settings.REDIS_DB,
        socket_connect_timeout=socket_timeout,
        socket_timeout=socket_timeout,
        decode_responses=True,
    )
