from fastapi import HTTPException
from urllib.parse import quote

from aciquery.clients.apic import apic_get, apic_login_session


def recursive_collect_filters(node: dict) -> list:
    filters = []

    for child in node.get("children", []):
        if "vzRsSubjFiltAtt" in child:
            attrs = child["vzRsSubjFiltAtt"]["attributes"]
            filt_name = attrs.get("tnVzFilterName", "")
            if filt_name:
                filters.append(filt_name)

        for _, class_obj in child.items():
            if isinstance(class_obj, dict):
                filters.extend(recursive_collect_filters(class_obj))

    return sorted(set(filters))


def list_contracts(tenant: str, site: str = "SH8") -> dict:
    s = apic_login_session(site)
    dn = f"uni/tn-{tenant}"

    data = apic_get(
        s,
        f"/api/node/mo/{quote(dn, safe='/-_.:')}.json",
        params={"query-target": "subtree", "target-subtree-class": "vzBrCP"},
    )

    items = []
    for item in data.get("imdata", []):
        if "vzBrCP" in item:
            attrs = item["vzBrCP"]["attributes"]
            items.append({
                "name": attrs.get("name", ""),
                "scope": attrs.get("scope", ""),
                "dn": attrs.get("dn", ""),
            })

    return {
        "tenant": tenant,
        "count": len(items),
        "contracts": sorted(items, key=lambda x: x["name"]),
    }


def contract_detail(tenant: str, contract: str, site: str = "SH8") -> dict:
    s = apic_login_session(site)
    dn = f"uni/tn-{tenant}/brc-{contract}"

    data = apic_get(
        s,
        f"/api/node/mo/{quote(dn, safe='/-_.:')}.json",
        params={"rsp-subtree": "full"},
    )
    imdata = data.get("imdata", [])

    if not imdata or "vzBrCP" not in imdata[0]:
        raise HTTPException(status_code=404, detail=f"Contract not found: {tenant}/{contract}")

    obj = imdata[0]["vzBrCP"]
    attrs = obj["attributes"]
    subjects = []

    for child in obj.get("children", []):
        if "vzSubj" in child:
            subj = child["vzSubj"]
            subj_attrs = subj["attributes"]
            subjects.append({
                "name": subj_attrs.get("name", ""),
                "dn": subj_attrs.get("dn", ""),
                "filters": recursive_collect_filters(subj),
            })

    return {
        "tenant": tenant,
        "contract": attrs.get("name", ""),
        "scope": attrs.get("scope", ""),
        "dn": attrs.get("dn", ""),
        "subjects": subjects,
    }


def contract_usage(tenant: str, contract: str, site: str = "SH8") -> dict:
    s = apic_login_session(site)
    dn = f"uni/tn-{tenant}"

    data = apic_get(
        s,
        f"/api/node/mo/{quote(dn, safe='/-_.:')}.json",
        params={
            "query-target": "subtree",
            "target-subtree-class": "fvRsCons,fvRsProv,vzRsAnyToCons,vzRsAnyToProv",
        },
    )

    consumers = []
    providers = []

    for item in data.get("imdata", []):
        if "fvRsCons" in item:
            attrs = item["fvRsCons"]["attributes"]
            if attrs.get("tnVzBrCPName", "") == contract:
                consumers.append({
                    "type": "fvRsCons",
                    "dn": attrs.get("dn", ""),
                    "contract": attrs.get("tnVzBrCPName", ""),
                })

        if "fvRsProv" in item:
            attrs = item["fvRsProv"]["attributes"]
            if attrs.get("tnVzBrCPName", "") == contract:
                providers.append({
                    "type": "fvRsProv",
                    "dn": attrs.get("dn", ""),
                    "contract": attrs.get("tnVzBrCPName", ""),
                })

        if "vzRsAnyToCons" in item:
            attrs = item["vzRsAnyToCons"]["attributes"]
            if attrs.get("tnVzBrCPName", "") == contract:
                consumers.append({
                    "type": "vzRsAnyToCons",
                    "dn": attrs.get("dn", ""),
                    "contract": attrs.get("tnVzBrCPName", ""),
                })

        if "vzRsAnyToProv" in item:
            attrs = item["vzRsAnyToProv"]["attributes"]
            if attrs.get("tnVzBrCPName", "") == contract:
                providers.append({
                    "type": "vzRsAnyToProv",
                    "dn": attrs.get("dn", ""),
                    "contract": attrs.get("tnVzBrCPName", ""),
                })

    is_config_in_use = bool(consumers or providers)

    return {
        "tenant": tenant,
        "contract": contract,
        "is_config_in_use": is_config_in_use,
        "consumer_count": len(consumers),
        "provider_count": len(providers),
        "consumers": consumers,
        "providers": providers,
        "status": "in_use" if is_config_in_use else "unused",
    }
