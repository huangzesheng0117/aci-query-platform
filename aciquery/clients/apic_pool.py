from aciquery.core.config import APIC_SITE_URLS, settings
from aciquery.core.db import get_redis_client

APIC_STATE_PREFIX = "aciquery:apic_site"


def normalize_apic_site(site=None) -> str:
    site = str(site or settings.APIC_DEFAULT_SITE).strip().upper()

    if site not in APIC_SITE_URLS or not APIC_SITE_URLS.get(site):
        site = settings.APIC_DEFAULT_SITE

    if site not in APIC_SITE_URLS or not APIC_SITE_URLS.get(site):
        site = "SH8"

    return site


def get_site_urls(site: str) -> list:
    site = normalize_apic_site(site)
    urls = APIC_SITE_URLS.get(site, [])
    if not urls:
        raise RuntimeError(f"No APIC URLs configured for site: {site}")
    return urls


def apic_state_key(site: str, name: str) -> str:
    return f"{APIC_STATE_PREFIX}:{site}:{name}"


def get_apic_active_index(site: str) -> int:
    site = normalize_apic_site(site)
    urls = get_site_urls(site)

    try:
        r = get_redis_client()
        raw = r.get(apic_state_key(site, "active_index"))
        if raw is None:
            r.set(apic_state_key(site, "active_index"), 0)
            return 0

        idx = int(raw)
        if idx < 0 or idx >= len(urls):
            idx = 0
            r.set(apic_state_key(site, "active_index"), 0)
        return idx
    except Exception:
        return 0


def get_apic_fail_count(site: str, index: int) -> int:
    site = normalize_apic_site(site)

    try:
        r = get_redis_client()
        raw = r.get(apic_state_key(site, f"fail_count:{index}"))
        return int(raw or 0)
    except Exception:
        return 0


def reset_apic_fail_count(site: str, index: int):
    site = normalize_apic_site(site)

    try:
        r = get_redis_client()
        r.delete(apic_state_key(site, f"fail_count:{index}"))
    except Exception:
        pass


def record_apic_success(site: str, index: int):
    reset_apic_fail_count(site, index)


def record_apic_failure(site: str, index: int) -> bool:
    site = normalize_apic_site(site)
    urls = get_site_urls(site)

    try:
        r = get_redis_client()
        key = apic_state_key(site, f"fail_count:{index}")
        fail_count = int(r.incr(key))

        if fail_count >= settings.APIC_FAIL_THRESHOLD:
            next_index = (index + 1) % len(urls)
            r.set(apic_state_key(site, "active_index"), next_index)
            r.delete(key)
            return True
    except Exception:
        pass

    return False


def get_apic_site_status(site: str) -> dict:
    site = normalize_apic_site(site)
    urls = get_site_urls(site)
    active_index = get_apic_active_index(site)

    items = []
    for idx, url in enumerate(urls):
        items.append({
            "index": idx,
            "url": url,
            "active": idx == active_index,
            "fail_count": get_apic_fail_count(site, idx),
        })

    return {
        "site": site,
        "active_index": active_index,
        "active_url": urls[active_index],
        "fail_threshold": settings.APIC_FAIL_THRESHOLD,
        "apics": items,
    }


def reset_apic_site_state(site: str):
    site = normalize_apic_site(site)
    urls = get_site_urls(site)

    try:
        r = get_redis_client()
        r.set(apic_state_key(site, "active_index"), 0)
        for idx, _ in enumerate(urls):
            r.delete(apic_state_key(site, f"fail_count:{idx}"))
    except Exception:
        pass
