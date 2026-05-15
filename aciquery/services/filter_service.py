from fastapi import HTTPException
from urllib.parse import quote

from aciquery.clients.apic import apic_get, apic_login_session


def normalize_port_value(value: str) -> str:
    value = str(value or "").strip()
    if not value or value in ["unspecified", "any"]:
        return "any"
    return value


def build_service_hint(entry: dict) -> str:
    prot = str(entry.get("prot", "") or "").strip()
    ether = str(entry.get("etherT", "") or "").strip()
    d_from = normalize_port_value(entry.get("dFromPort", ""))
    d_to = normalize_port_value(entry.get("dToPort", ""))

    if prot in ["tcp", "udp"]:
        if d_from == "any" and d_to == "any":
            return f"{prot}/any"
        if d_from == d_to:
            return f"{prot}/{d_from}"
        return f"{prot}/{d_from}-{d_to}"

    if prot and prot != "unspecified":
        return prot

    if ether and ether != "unspecified":
        return ether

    return "any"


def build_filter_entry_map(tenant: str, site: str = "SH8") -> dict:
    s = apic_login_session(site)
    dn = f"uni/tn-{tenant}"

    data = apic_get(
        s,
        f"/api/node/mo/{quote(dn, safe='/-_.:')}.json",
        params={
            "query-target": "subtree",
            "target-subtree-class": "vzFilter",
            "rsp-subtree": "full",
        },
    )

    filter_map = {}

    for item in data.get("imdata", []):
        if "vzFilter" not in item:
            continue

        filter_obj = item["vzFilter"]
        filter_name = filter_obj["attributes"].get("name", "")
        entries = []

        for child in filter_obj.get("children", []):
            if "vzEntry" in child:
                attrs = child["vzEntry"]["attributes"]
                entry = {
                    "name": attrs.get("name", ""),
                    "etherT": attrs.get("etherT", ""),
                    "prot": attrs.get("prot", ""),
                    "sFromPort": attrs.get("sFromPort", ""),
                    "sToPort": attrs.get("sToPort", ""),
                    "dFromPort": attrs.get("dFromPort", ""),
                    "dToPort": attrs.get("dToPort", ""),
                }
                entry["service_hint"] = build_service_hint(entry)
                entries.append(entry)

        filter_map[filter_name] = entries

    return filter_map


def filter_detail(tenant: str, filter_name: str, site: str = "SH8") -> dict:
    filter_entry_map = build_filter_entry_map(tenant, site)

    if filter_name not in filter_entry_map:
        raise HTTPException(status_code=404, detail=f"Filter not found: {tenant}/{filter_name}")

    entries = filter_entry_map.get(filter_name, [])
    services = sorted(set([
        item.get("service_hint", "")
        for item in entries
        if item.get("service_hint", "")
    ]))

    return {
        "tenant": tenant,
        "filter": filter_name,
        "entry_count": len(entries),
        "services": services,
        "entries": entries,
    }
