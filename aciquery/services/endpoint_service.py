from fastapi import HTTPException
from urllib.parse import quote

from aciquery.clients.apic import apic_get, apic_login_session
from aciquery.services.parsers import parse_cep_dn, parse_path_dn


def build_endpoint_payload(cep_obj: dict) -> dict:
    attrs = cep_obj["fvCEp"]["attributes"]
    children = cep_obj["fvCEp"].get("children", [])

    tenant, app_profile, epg = parse_cep_dn(attrs.get("dn", ""))
    ip_list = []
    path_dn = ""

    for child in children:
        if "fvIp" in child:
            ip_addr = child["fvIp"]["attributes"].get("addr", "")
            if ip_addr:
                ip_list.append(ip_addr)

        if "fvRsCEpToPathEp" in child:
            path_dn = child["fvRsCEpToPathEp"]["attributes"].get("tDn", "")

    leaf, interface = parse_path_dn(path_dn)

    return {
        "mac": attrs.get("mac", ""),
        "name": attrs.get("name", ""),
        "encap": attrs.get("encap", ""),
        "lcC": attrs.get("lcC", ""),
        "dn": attrs.get("dn", ""),
        "tenant": tenant,
        "app_profile": app_profile,
        "epg": epg,
        "ip_list": ip_list,
        "path_dn": path_dn,
        "leaf": leaf,
        "interface": interface,
    }


def get_endpoint_by_ip(ip: str, site: str = "SH8") -> dict:
    s = apic_login_session(site)
    data = apic_get(
        s,
        "/api/node/class/fvIp.json",
        params={"query-target-filter": f'eq(fvIp.addr,"{ip}")'},
    )
    imdata = data.get("imdata", [])
    if not imdata:
        raise HTTPException(status_code=404, detail=f"Endpoint IP not found: {ip}")

    ip_dn = imdata[0]["fvIp"]["attributes"].get("dn", "")
    cep_dn = ip_dn.rsplit("/ip-[", 1)[0]

    cep_data = apic_get(
        s,
        f"/api/node/mo/{quote(cep_dn, safe='/-_.:')}.json",
        params={"rsp-subtree": "children", "rsp-subtree-class": "fvIp,fvRsCEpToPathEp"},
    )
    cep_imdata = cep_data.get("imdata", [])
    if not cep_imdata or "fvCEp" not in cep_imdata[0]:
        raise HTTPException(status_code=404, detail=f"fvCEp not found for IP: {ip}")

    result = build_endpoint_payload(cep_imdata[0])
    result["query_ip"] = ip
    return result


def get_endpoint_by_mac(mac: str, site: str = "SH8") -> dict:
    s = apic_login_session(site)
    data = apic_get(
        s,
        "/api/node/class/fvCEp.json",
        params={"query-target-filter": f'eq(fvCEp.mac,"{mac}")'},
    )
    imdata = data.get("imdata", [])
    if not imdata:
        raise HTTPException(status_code=404, detail=f"Endpoint MAC not found: {mac}")

    cep_dn = imdata[0]["fvCEp"]["attributes"].get("dn", "")

    cep_data = apic_get(
        s,
        f"/api/node/mo/{quote(cep_dn, safe='/-_.:')}.json",
        params={"rsp-subtree": "children", "rsp-subtree-class": "fvIp,fvRsCEpToPathEp"},
    )
    cep_imdata = cep_data.get("imdata", [])
    if not cep_imdata or "fvCEp" not in cep_imdata[0]:
        raise HTTPException(status_code=404, detail=f"fvCEp not found for MAC: {mac}")

    result = build_endpoint_payload(cep_imdata[0])
    result["query_mac"] = mac
    return result
