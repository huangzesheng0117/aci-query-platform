import re
from urllib.parse import quote

from fastapi import HTTPException

from aciquery.clients.apic import apic_get, apic_login_session
from aciquery.services.parsers import (
    normalize_interface_name,
    parse_cep_dn,
    parse_path_dn,
)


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


def _extract_class_attrs(data: dict, class_name: str) -> list:
    return [
        item[class_name].get("attributes", {})
        for item in data.get("imdata", [])
        if class_name in item
    ]


def _validate_device_name(device_name: str) -> str:
    device_name = str(device_name or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", device_name):
        raise HTTPException(status_code=400, detail="invalid device_name")
    return device_name


def _endpoint_dn_from_relation_dn(relation_dn: str) -> str:
    relation_dn = str(relation_dn or "")
    for marker in ("/rscEpToPathEp-[", "/rsCEpToPathEp-["):
        if marker in relation_dn:
            return relation_dn.split(marker, 1)[0]
    return ""


def _path_type(path_dn: str) -> str:
    _, pathep = parse_path_dn(path_dn)
    if "/protpaths-" in path_dn:
        return "vpc"
    if re.fullmatch(r"eth\d+/\d+(?:/\d+)?", pathep or "", re.I):
        return "physical"
    return "port-channel"


def _path_matches_node(path_dn: str, pod_id: str, node_id: str, pathep: str) -> bool:
    leaf, actual_pathep = parse_path_dn(path_dn)
    if actual_pathep != pathep:
        return False

    if path_dn.startswith(f"topology/pod-{pod_id}/paths-{node_id}/"):
        return True

    if path_dn.startswith(f"topology/pod-{pod_id}/protpaths-"):
        return node_id in str(leaf).split("-")

    return False


def _safe_int(value, default=0) -> int:
    try:
        return int(str(value).strip())
    except Exception:
        return default


def _active_members(attrs: dict) -> list:
    raw = str(attrs.get("activeMbrs", "") or "")
    return sorted({
        item.strip().lower()
        for item in raw.split(",")
        if item.strip() and item.strip().lower() != "unspecified"
    })


def _aggregate_id_from_runtime(attrs: dict) -> str:
    match = re.search(r"/aggr-\[(po\d+)\]/aggrif$", str(attrs.get("dn", "")), re.I)
    return match.group(1).lower() if match else ""


def _slim_physical_interface(attrs: dict) -> dict:
    keys = ("id", "descr", "adminSt", "mode", "usage", "bundleIndex", "dn")
    return {key: attrs.get(key, "") for key in keys}


def _slim_aggregate_interface(attrs: dict, runtime: dict = None) -> dict:
    keys = (
        "id", "name", "pcId", "adminSt", "operSt", "activePorts",
        "speed", "mode", "usage", "dn"
    )
    result = {key: attrs.get(key, "") for key in keys}
    if runtime:
        result["active_members"] = _active_members(runtime)
        result["runtime_operSt"] = runtime.get("operSt", "")
        result["runtime_operStQual"] = runtime.get("operStQual", "")
        result["runtime_speed"] = runtime.get("operSpeed", "")
        result["runtime_dn"] = runtime.get("dn", "")
    return result


def get_endpoints_by_interface(
    device_name: str,
    interface_name: str,
    site: str = "SH8",
) -> dict:
    device_name = _validate_device_name(device_name)

    try:
        normalized_interface = normalize_interface_name(interface_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    session = apic_login_session(site)

    node_data = apic_get(
        session,
        "/api/node/class/fabricNode.json",
        params={
            "query-target-filter": f'eq(fabricNode.name,"{device_name}")',
            "page-size": "20",
            "page": "0",
        },
    )
    nodes = _extract_class_attrs(node_data, "fabricNode")

    if not nodes:
        raise HTTPException(status_code=404, detail=f"ACI device not found: {device_name}")
    if len(nodes) > 1:
        raise HTTPException(
            status_code=409,
            detail=f"multiple fabricNode objects matched device: {device_name}",
        )

    node = nodes[0]
    node_id = str(node.get("id", "")).strip()
    pod_id = str(node.get("podId", "1") or "1").strip()
    role = str(node.get("role", "")).strip()

    if role and role != "leaf":
        raise HTTPException(
            status_code=400,
            detail=f"device is not a leaf node: {device_name} role={role}",
        )

    node_dn = f"topology/pod-{pod_id}/node-{node_id}"

    def load_node_class(class_name: str) -> list:
        data = apic_get(
            session,
            f"/api/node/mo/{quote(node_dn, safe='/-_.:')}.json",
            params={
                "query-target": "subtree",
                "target-subtree-class": class_name,
                "page-size": "500",
                "page": "0",
            },
        )
        return _extract_class_attrs(data, class_name)

    physical_interfaces = load_node_class("l1PhysIf")
    aggregate_interfaces = load_node_class("pcAggrIf")
    aggregate_runtime = load_node_class("ethpmAggrIf")

    runtime_by_po = {
        aggregate_id: item
        for item in aggregate_runtime
        if (aggregate_id := _aggregate_id_from_runtime(item))
    }

    input_type = "bundle-policy-group"
    physical = None
    aggregate = None
    aggregate_runtime_item = None
    bundle_name = ""

    if re.fullmatch(r"eth\d+/\d+(?:/\d+)?", normalized_interface, re.I):
        input_type = "physical"
        physical = next(
            (
                item
                for item in physical_interfaces
                if str(item.get("id", "")).lower() == normalized_interface.lower()
            ),
            None,
        )
        if not physical:
            raise HTTPException(
                status_code=404,
                detail=f"physical interface not found on {device_name}: {normalized_interface}",
            )

        aggregate_po = next(
            (
                po_id
                for po_id, runtime in runtime_by_po.items()
                if normalized_interface.lower() in _active_members(runtime)
            ),
            "",
        )

        if not aggregate_po:
            bundle_index = _safe_int(physical.get("bundleIndex", 0))
            if bundle_index > 0:
                aggregate_po = f"po{bundle_index}"

        if aggregate_po:
            aggregate = next(
                (
                    item
                    for item in aggregate_interfaces
                    if str(item.get("id", "")).lower() == aggregate_po
                ),
                None,
            )
            aggregate_runtime_item = runtime_by_po.get(aggregate_po)

    elif re.fullmatch(r"po\d+", normalized_interface, re.I):
        input_type = "port-channel"
        aggregate = next(
            (
                item
                for item in aggregate_interfaces
                if str(item.get("id", "")).lower() == normalized_interface.lower()
            ),
            None,
        )
        if not aggregate:
            raise HTTPException(
                status_code=404,
                detail=f"Port-Channel not found on {device_name}: {normalized_interface}",
            )
        aggregate_runtime_item = runtime_by_po.get(normalized_interface.lower())

    else:
        aggregate = next(
            (
                item
                for item in aggregate_interfaces
                if str(item.get("name", "")).casefold()
                == normalized_interface.casefold()
            ),
            None,
        )
        if not aggregate:
            raise HTTPException(
                status_code=404,
                detail=(
                    f"bundle policy-group not found on {device_name}: "
                    f"{normalized_interface}"
                ),
            )
        aggregate_runtime_item = runtime_by_po.get(
            str(aggregate.get("id", "")).lower()
        )

    if aggregate:
        bundle_name = str(aggregate.get("name", "")).strip()

    relation_map = {}
    relation_query_meta = []

    def collect_relations(query_filter: str, matcher):
        data = apic_get(
            session,
            "/api/node/class/fvRsCEpToPathEp.json",
            params={
                "query-target-filter": query_filter,
                "page-size": "500",
                "page": "0",
            },
        )
        attrs_list = _extract_class_attrs(data, "fvRsCEpToPathEp")
        matched = 0

        for attrs in attrs_list:
            target_dn = str(attrs.get("tDn", ""))
            if not matcher(target_dn):
                continue
            relation_key = str(attrs.get("dn") or target_dn)
            relation_map[relation_key] = attrs
            matched += 1

        relation_query_meta.append(
            {
                "filter": query_filter,
                "totalCount": _safe_int(data.get("totalCount", len(attrs_list))),
                "returned": len(attrs_list),
                "matched": matched,
            }
        )

    candidate_paths = []

    if physical:
        physical_id = str(physical.get("id", normalized_interface))
        physical_path = (
            f"topology/pod-{pod_id}/paths-{node_id}/pathep-[{physical_id}]"
        )
        candidate_paths.append(physical_path)
        collect_relations(
            f'eq(fvRsCEpToPathEp.tDn,"{physical_path}")',
            lambda target_dn, expected=physical_path: target_dn == expected,
        )

    if bundle_name:
        candidate_paths.append(
            f"topology/pod-{pod_id}/paths-{node_id}/pathep-[{bundle_name}]"
        )
        collect_relations(
            f'wcard(fvRsCEpToPathEp.tDn,"{bundle_name}")',
            lambda target_dn, name=bundle_name: _path_matches_node(
                target_dn,
                pod_id,
                node_id,
                name,
            ),
        )

    grouped_relations = {}
    for relation in relation_map.values():
        endpoint_dn = _endpoint_dn_from_relation_dn(relation.get("dn", ""))
        if endpoint_dn:
            grouped_relations.setdefault(endpoint_dn, []).append(relation)

    endpoints = []
    warnings = []

    for endpoint_dn, relations in grouped_relations.items():
        try:
            endpoint_data = apic_get(
                session,
                f"/api/node/mo/{quote(endpoint_dn, safe='/-_.:')}.json",
                params={
                    "rsp-subtree": "children",
                    "rsp-subtree-class": "fvIp,fvRsCEpToPathEp",
                },
            )
            imdata = endpoint_data.get("imdata", [])
            if not imdata or "fvCEp" not in imdata[0]:
                warnings.append(f"fvCEp not returned: {endpoint_dn}")
                continue

            payload = build_endpoint_payload(imdata[0])
            matched_paths = []

            for relation in relations:
                target_dn = str(relation.get("tDn", ""))
                leaf, pathep = parse_path_dn(target_dn)
                matched_paths.append(
                    {
                        "type": _path_type(target_dn),
                        "leaf": leaf,
                        "interface": pathep,
                        "path_dn": target_dn,
                        "relation_dn": relation.get("dn", ""),
                    }
                )

            matched_paths = sorted(
                matched_paths,
                key=lambda item: (item["type"], item["path_dn"]),
            )

            if matched_paths:
                payload["path_dn"] = matched_paths[0]["path_dn"]
                payload["leaf"] = matched_paths[0]["leaf"]
                payload["interface"] = matched_paths[0]["interface"]

            payload["matched_paths"] = matched_paths
            endpoints.append(payload)

        except Exception as exc:
            warnings.append(f"{endpoint_dn}: {exc}")

    endpoints.sort(key=lambda item: (item.get("mac", ""), item.get("dn", "")))

    truncated = any(
        item["totalCount"] > item["returned"]
        for item in relation_query_meta
    )

    matched_path_types = sorted(
        {
            path.get("type", "")
            for endpoint in endpoints
            for path in endpoint.get("matched_paths", [])
            if path.get("type")
        }
    )

    if matched_path_types:
        resolved_type = "+".join(matched_path_types)
    elif aggregate:
        resolved_type = "aggregate"
    else:
        resolved_type = input_type

    return {
        "status": "ok",
        "site": site,
        "device": {
            "name": node.get("name", device_name),
            "node_id": node_id,
            "pod_id": pod_id,
            "role": role,
            "model": node.get("model", ""),
            "serial": node.get("serial", ""),
            "dn": node.get("dn", ""),
        },
        "query": {
            "device_name": device_name,
            "interface_input": interface_name,
            "normalized_interface": normalized_interface,
            "input_type": input_type,
        },
        "resolved_interface": {
            "resolved_type": resolved_type,
            "physical": _slim_physical_interface(physical) if physical else None,
            "aggregate": (
                _slim_aggregate_interface(aggregate, aggregate_runtime_item)
                if aggregate
                else None
            ),
            "bundle_policy_group": bundle_name,
            "candidate_paths": candidate_paths,
            "matched_path_types": matched_path_types,
        },
        "summary": {
            "endpoint_count": len(endpoints),
            "relation_count": len(relation_map),
            "truncated": truncated,
        },
        "relation_queries": relation_query_meta,
        "endpoints": endpoints,
        "warnings": warnings,
        "notes": [
            "物理接口会同时检查自身Path以及所属Port-Channel/vPC逻辑Path。",
            "物理成员口通过ethpmAggrIf.activeMbrs映射到pcAggrIf。",
            "Port-Channel和vPC以APIC实际fvRsCEpToPathEp.tDn结果区分，不按名称猜测。",
            "接口下无Endpoint时返回空列表，不代表接口一定没有实时业务流量。",
        ],
    }
