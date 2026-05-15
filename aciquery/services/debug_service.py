from fastapi import HTTPException
from urllib.parse import quote

from aciquery.clients.apic import apic_login_session, apic_raw_get

DEBUG_ALLOWED_CLASSES = {
    "fvCEp",
    "fvIp",
    "fvAEPg",
    "fvBD",
    "fvSubnet",
    "fvRsBd",
    "fvRsCons",
    "fvRsProv",
    "vzBrCP",
    "vzSubj",
    "vzFilter",
    "vzEntry",
    "vzRsSubjFiltAtt",
    "vzRsAnyToCons",
    "vzRsAnyToProv",
    "fvCtx",
    "l3extOut",
    "l3extInstP",
    "fvRsPathAtt",
    "fvRsCEpToPathEp",
}

DEBUG_ALLOWED_RSP_SUBTREE = {"no", "children", "full"}
DEBUG_ALLOWED_QUERY_TARGET = {"children", "subtree"}


def validate_debug_class_name(class_name: str) -> str:
    class_name = str(class_name or "").strip()

    if class_name not in DEBUG_ALLOWED_CLASSES:
        raise HTTPException(status_code=400, detail=f"class not allowed: {class_name}")

    return class_name


def validate_debug_class_list(value: str) -> str:
    value = str(value or "").strip()
    if not value:
        return ""

    items = [x.strip() for x in value.split(",") if x.strip()]
    for item in items:
        validate_debug_class_name(item)

    return ",".join(items)


def validate_debug_dn(dn: str) -> str:
    dn = str(dn or "").strip()

    if not dn:
        raise HTTPException(status_code=400, detail="dn is required")

    allowed_prefixes = (
        "uni/tn-",
        "uni/fabric",
        "uni/infra",
        "topology/",
    )

    if not dn.startswith(allowed_prefixes):
        raise HTTPException(status_code=400, detail="dn prefix not allowed")

    if ".." in dn or "://" in dn:
        raise HTTPException(status_code=400, detail="invalid dn")

    return dn


def debug_allowed_classes() -> dict:
    return {
        "status": "ok",
        "allowed_classes": sorted(DEBUG_ALLOWED_CLASSES),
        "allowed_rsp_subtree": sorted(DEBUG_ALLOWED_RSP_SUBTREE),
        "allowed_query_target": sorted(DEBUG_ALLOWED_QUERY_TARGET),
        "notes": [
            "Debug Raw仅用于只读排障。",
            "当前接口不开放任意APIC URL，只允许白名单class和受限制DN。",
            "普通查询建议优先使用Endpoint/Contract/Filter/Reachability页面。",
        ],
    }


def debug_raw_class(class_name: str, tenant: str = "", page_size: int = 10, page: int = 0, query_target_filter: str = "", site: str = "SH8") -> dict:
    class_name = validate_debug_class_name(class_name)
    s = apic_login_session(site)

    params = {
        "page-size": str(page_size),
        "page": str(page),
    }

    if query_target_filter:
        params["query-target-filter"] = query_target_filter

    if tenant:
        dn = f"uni/tn-{tenant}"
        api_path = f"/api/node/mo/{quote(dn, safe='/-_.:')}.json"
        params["query-target"] = "subtree"
        params["target-subtree-class"] = class_name
    else:
        api_path = f"/api/node/class/{class_name}.json"

    data = apic_raw_get(s, api_path, params=params)
    imdata = data.get("imdata", [])

    return {
        "status": "ok",
        "mode": "class",
        "class_name": class_name,
        "tenant": tenant,
        "site": site,
        "api_path": api_path,
        "params": params,
        "count": len(imdata),
        "totalCount": data.get("totalCount", ""),
        "imdata": imdata,
    }


def debug_raw_mo(dn: str, rsp_subtree: str = "children", rsp_subtree_class: str = "", query_target: str = "", target_subtree_class: str = "", site: str = "SH8") -> dict:
    dn = validate_debug_dn(dn)

    rsp_subtree = str(rsp_subtree or "children").strip()
    if rsp_subtree not in DEBUG_ALLOWED_RSP_SUBTREE:
        raise HTTPException(status_code=400, detail=f"rsp_subtree not allowed: {rsp_subtree}")

    rsp_subtree_class = validate_debug_class_list(rsp_subtree_class)
    target_subtree_class = validate_debug_class_list(target_subtree_class)

    query_target = str(query_target or "").strip()
    if query_target and query_target not in DEBUG_ALLOWED_QUERY_TARGET:
        raise HTTPException(status_code=400, detail=f"query_target not allowed: {query_target}")

    params = {
        "rsp-subtree": rsp_subtree,
    }

    if rsp_subtree_class:
        params["rsp-subtree-class"] = rsp_subtree_class

    if query_target:
        params["query-target"] = query_target

    if target_subtree_class:
        params["target-subtree-class"] = target_subtree_class

    s = apic_login_session(site)
    api_path = f"/api/node/mo/{quote(dn, safe='/-_.:')}.json"
    data = apic_raw_get(s, api_path, params=params)
    imdata = data.get("imdata", [])

    return {
        "status": "ok",
        "mode": "mo",
        "dn": dn,
        "site": site,
        "api_path": api_path,
        "params": params,
        "count": len(imdata),
        "totalCount": data.get("totalCount", ""),
        "imdata": imdata,
    }
