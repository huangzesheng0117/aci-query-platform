import requests

from aciquery.clients.apic_pool import (
    get_apic_active_index,
    get_site_urls,
    normalize_apic_site,
    record_apic_failure,
    record_apic_success,
)
from aciquery.core.cache import (
    build_apic_cache_key,
    cache_get_json,
    cache_set_json,
    cache_ttl_for_apic_get,
)
from aciquery.core.config import settings


def apic_login_session(site=None) -> requests.Session:
    site = normalize_apic_site(site)
    urls = get_site_urls(site)
    last_error = None

    for _ in range(len(urls)):
        active_index = get_apic_active_index(site)
        base_url = urls[active_index].rstrip("/")

        try:
            s = requests.Session()
            s.apic_site = site
            s.apic_index = active_index
            s.apic_base_url = base_url

            url = f"{base_url}/api/aaaLogin.json"
            payload = {
                "aaaUser": {
                    "attributes": {
                        "name": settings.APIC_USERNAME,
                        "pwd": settings.APIC_PASSWORD,
                    }
                }
            }

            resp = s.post(url, json=payload, verify=settings.APIC_VERIFY_SSL, timeout=15)
            resp.raise_for_status()
            body = resp.json()

            if not body.get("imdata"):
                raise RuntimeError("APIC login returned empty imdata")

            record_apic_success(site, active_index)
            return s

        except Exception as e:
            last_error = e
            switched = record_apic_failure(site, active_index)
            if switched:
                continue
            break

    raise RuntimeError(f"APIC login failed for site {site}: {last_error}")


def apic_get(session: requests.Session, api_path: str, params=None) -> dict:
    base_url = getattr(session, "apic_base_url", settings.APIC_BASE_URL).rstrip("/")
    site = getattr(session, "apic_site", settings.APIC_DEFAULT_SITE)
    index = getattr(session, "apic_index", 0)

    cache_key = build_apic_cache_key(f"{base_url}{api_path}", params)
    cached = cache_get_json(cache_key)
    if cached is not None:
        return cached

    url = f"{base_url}{api_path}"

    try:
        resp = session.get(url, params=params, verify=settings.APIC_VERIFY_SSL, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        record_apic_success(site, index)

        ttl = cache_ttl_for_apic_get(api_path, params)
        cache_set_json(cache_key, data, ttl)

        return data

    except Exception:
        record_apic_failure(site, index)
        raise


def apic_raw_get(session: requests.Session, api_path: str, params=None) -> dict:
    base_url = getattr(session, "apic_base_url", settings.APIC_BASE_URL).rstrip("/")
    url = f"{base_url}{api_path}"
    resp = session.get(url, params=params, verify=settings.APIC_VERIFY_SSL, timeout=30)
    resp.raise_for_status()
    return resp.json()
