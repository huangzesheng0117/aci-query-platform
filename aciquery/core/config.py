import os
import urllib3


class Settings:
    APP_NAME = os.getenv("APP_NAME", "aci-query-platform")
    APP_ENV = os.getenv("APP_ENV", "dev")

    APIC_BASE_URL = os.getenv("APIC_BASE_URL", "").rstrip("/")
    APIC_USERNAME = os.getenv("APIC_USERNAME", "")
    APIC_PASSWORD = os.getenv("APIC_PASSWORD", "")
    APIC_VERIFY_SSL = os.getenv("APIC_VERIFY_SSL", "false").lower() == "true"

    APIC_DEFAULT_SITE = os.getenv("APIC_DEFAULT_SITE", "SH8").strip().upper()
    APIC_FAIL_THRESHOLD = int(os.getenv("APIC_FAIL_THRESHOLD", "3"))

    APIC_SH8_URLS = [
        x.strip().rstrip("/")
        for x in os.getenv("APIC_SH8_URLS", APIC_BASE_URL).split(",")
        if x.strip()
    ]

    APIC_SH16_URLS = [
        x.strip().rstrip("/")
        for x in os.getenv("APIC_SH16_URLS", "").split(",")
        if x.strip()
    ]

    POSTGRES_HOST = os.getenv("POSTGRES_HOST", "")
    POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
    POSTGRES_DB = os.getenv("POSTGRES_DB", "")
    POSTGRES_USER = os.getenv("POSTGRES_USER", "")
    POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "")

    REDIS_HOST = os.getenv("REDIS_HOST", "")
    REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB = int(os.getenv("REDIS_DB", "0"))
    REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")

    CACHE_ENABLED = os.getenv("CACHE_ENABLED", "true").lower() == "true"
    CACHE_TTL_ENDPOINT = int(os.getenv("CACHE_TTL_ENDPOINT", "30"))
    CACHE_TTL_POLICY = int(os.getenv("CACHE_TTL_POLICY", "300"))
    CACHE_TTL_DEFAULT = int(os.getenv("CACHE_TTL_DEFAULT", "60"))
    CACHE_VERSION = os.getenv("CACHE_VERSION", "v1")


settings = Settings()

APIC_SITE_URLS = {
    "SH8": settings.APIC_SH8_URLS,
    "SH16": settings.APIC_SH16_URLS,
}

if not settings.APIC_VERIFY_SSL:
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
