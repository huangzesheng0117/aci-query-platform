import ipaddress
from urllib.parse import quote

from aciquery.clients.apic import apic_get, apic_login_session
from aciquery.services.contract_service import recursive_collect_filters
from aciquery.services.filter_service import build_filter_entry_map
from aciquery.services.parsers import normalize_input_target, normalize_subnet_value, parse_epg_dn


def build_bd_subnet_map(tenant: str, site: str = "SH8") -> dict:
    s = apic_login_session(site)
    dn = f"uni/tn-{tenant}"

    data = apic_get(
        s,
        f"/api/node/mo/{quote(dn, safe='/-_.:')}.json",
        params={
            "query-target": "subtree",
            "target-subtree-class": "fvBD",
            "rsp-subtree": "children",
            "rsp-subtree-class": "fvSubnet",
        },
    )

    bd_map = {}

    for item in data.get("imdata", []):
        if "fvBD" not in item:
            continue

        bd_obj = item["fvBD"]
        bd_name = bd_obj["attributes"].get("name", "")
        subnet_list = []

        for child in bd_obj.get("children", []):
            if "fvSubnet" in child:
                subnet_ip = child["fvSubnet"]["attributes"].get("ip", "")
                normalized = normalize_subnet_value(subnet_ip)
                if normalized:
                    subnet_list.append(normalized)

        bd_map[bd_name] = sorted(set(subnet_list))

    return bd_map


def build_epg_inventory(tenant: str, site: str = "SH8") -> list:
    s = apic_login_session(site)
    dn = f"uni/tn-{tenant}"

    epg_data = apic_get(
        s,
        f"/api/node/mo/{quote(dn, safe='/-_.:')}.json",
        params={
            "query-target": "subtree",
            "target-subtree-class": "fvAEPg",
            "rsp-subtree": "children",
            "rsp-subtree-class": "fvRsBd",
        },
    )

    bd_subnet_map = build_bd_subnet_map(tenant, site)
    inventory = []

    for item in epg_data.get("imdata", []):
        if "fvAEPg" not in item:
            continue

        obj = item["fvAEPg"]
        attrs = obj["attributes"]
        epg_dn = attrs.get("dn", "")
        app_profile, epg_name = parse_epg_dn(epg_dn)

        bd_name = ""
        for child in obj.get("children", []):
            if "fvRsBd" in child:
                bd_name = child["fvRsBd"]["attributes"].get("tnFvBDName", "")
                break

        inventory.append({
            "tenant": tenant,
            "dn": epg_dn,
            "app_profile": app_profile,
            "epg": epg_name,
            "bd": bd_name,
            "subnets": bd_subnet_map.get(bd_name, []),
        })

    return inventory


def find_matching_epgs(inventory: list, target_value: str):
    parsed = normalize_input_target(target_value)
    matches = []

    for item in inventory:
        item_subnets = item.get("subnets", [])
        reason = ""

        if parsed["type"] == "subnet":
            if parsed["network"] in item_subnets:
                reason = "bd_subnet"
            elif parsed["network_address"] in item.get("epg", ""):
                reason = "epg_name_heuristic"
        else:
            for subnet in item_subnets:
                try:
                    if ipaddress.ip_address(parsed["ip"]) in ipaddress.ip_network(subnet, strict=False):
                        reason = "bd_subnet"
                        break
                except Exception:
                    continue

        if reason:
            copied = dict(item)
            copied["match_reason"] = reason
            matches.append(copied)

    deduped = []
    seen = set()

    for item in matches:
        key = item.get("dn", "")
        if key not in seen:
            deduped.append(item)
            seen.add(key)

    return parsed, deduped


def build_contract_relation_maps(tenant: str, site: str = "SH8"):
    s = apic_login_session(site)
    dn = f"uni/tn-{tenant}"

    data = apic_get(
        s,
        f"/api/node/mo/{quote(dn, safe='/-_.:')}.json",
        params={
            "query-target": "subtree",
            "target-subtree-class": "fvRsCons,fvRsProv",
        },
    )

    consumers_map = {}
    providers_map = {}

    for item in data.get("imdata", []):
        if "fvRsCons" in item:
            attrs = item["fvRsCons"]["attributes"]
            rel_dn = attrs.get("dn", "")
            parent_dn = rel_dn.rsplit("/rscons-", 1)[0]
            contract_name = attrs.get("tnVzBrCPName", "")

            if parent_dn and contract_name:
                consumers_map.setdefault(parent_dn, set()).add(contract_name)

        if "fvRsProv" in item:
            attrs = item["fvRsProv"]["attributes"]
            rel_dn = attrs.get("dn", "")
            parent_dn = rel_dn.rsplit("/rsprov-", 1)[0]
            contract_name = attrs.get("tnVzBrCPName", "")

            if parent_dn and contract_name:
                providers_map.setdefault(parent_dn, set()).add(contract_name)

    return consumers_map, providers_map


def build_contract_detail_map(tenant: str, site: str = "SH8") -> dict:
    s = apic_login_session(site)
    dn = f"uni/tn-{tenant}"

    filter_entry_map = build_filter_entry_map(tenant, site)

    data = apic_get(
        s,
        f"/api/node/mo/{quote(dn, safe='/-_.:')}.json",
        params={
            "query-target": "subtree",
            "target-subtree-class": "vzBrCP",
            "rsp-subtree": "full",
        },
    )

    contract_map = {}

    for item in data.get("imdata", []):
        if "vzBrCP" not in item:
            continue

        obj = item["vzBrCP"]
        attrs = obj["attributes"]
        contract_name = attrs.get("name", "")
        scope = attrs.get("scope", "")
        subjects = []
        all_filter_names = []
        all_service_hints = []

        for child in obj.get("children", []):
            if "vzSubj" not in child:
                continue

            subj = child["vzSubj"]
            subj_attrs = subj["attributes"]
            filter_names = recursive_collect_filters(subj)

            filter_blocks = []
            for filter_name in filter_names:
                entries = filter_entry_map.get(filter_name, [])
                filter_blocks.append({
                    "filter_name": filter_name,
                    "entries": entries,
                })

                for entry in entries:
                    hint = entry.get("service_hint", "")
                    if hint:
                        all_service_hints.append(hint)

            subjects.append({
                "subject_name": subj_attrs.get("name", ""),
                "filter_names": filter_names,
                "filters": filter_blocks,
            })
            all_filter_names.extend(filter_names)

        contract_map[contract_name] = {
            "contract": contract_name,
            "scope": scope,
            "subject_names": sorted(set([
                x.get("subject_name", "")
                for x in subjects
                if x.get("subject_name", "")
            ])),
            "filter_names": sorted(set(all_filter_names)),
            "services": sorted(set(all_service_hints)),
            "subjects": subjects,
        }

    return contract_map


def summarize_contract_hits(contract_names: list, contract_map: dict) -> list:
    results = []

    for name in contract_names:
        item = contract_map.get(name, {})
        results.append({
            "contract": name,
            "scope": item.get("scope", ""),
            "subject_names": item.get("subject_names", []),
            "filter_names": item.get("filter_names", []),
            "services": item.get("services", []),
        })

    return results


def analyze_epg_pair(src_item: dict, dst_item: dict, consumers_map: dict, providers_map: dict, contract_map: dict) -> dict:
    src_dn = src_item.get("dn", "")
    dst_dn = dst_item.get("dn", "")

    src_consumes = consumers_map.get(src_dn, set())
    src_provides = providers_map.get(src_dn, set())
    dst_consumes = consumers_map.get(dst_dn, set())
    dst_provides = providers_map.get(dst_dn, set())

    src_to_dst_contracts = sorted(src_consumes & dst_provides)
    dst_to_src_contracts = sorted(dst_consumes & src_provides)

    src_to_dst_allowed = bool(src_to_dst_contracts)
    dst_to_src_allowed = bool(dst_to_src_contracts)

    return {
        "src_app_profile": src_item.get("app_profile", ""),
        "src_epg": src_item.get("epg", ""),
        "src_bd": src_item.get("bd", ""),
        "src_dn": src_dn,
        "dst_app_profile": dst_item.get("app_profile", ""),
        "dst_epg": dst_item.get("epg", ""),
        "dst_bd": dst_item.get("bd", ""),
        "dst_dn": dst_dn,
        "src_to_dst_allowed": src_to_dst_allowed,
        "src_to_dst_contracts": src_to_dst_contracts,
        "src_to_dst_contract_details": summarize_contract_hits(src_to_dst_contracts, contract_map),
        "dst_to_src_allowed": dst_to_src_allowed,
        "dst_to_src_contracts": dst_to_src_contracts,
        "dst_to_src_contract_details": summarize_contract_hits(dst_to_src_contracts, contract_map),
        "bidirectional": src_to_dst_allowed and dst_to_src_allowed,
    }


def subnet_reachability(tenant: str, src_subnet: str, dst_subnet: str, site: str = "SH8") -> dict:
    inventory = build_epg_inventory(tenant, site)
    src_parsed, src_matches = find_matching_epgs(inventory, src_subnet)
    dst_parsed, dst_matches = find_matching_epgs(inventory, dst_subnet)

    consumers_map, providers_map = build_contract_relation_maps(tenant, site)
    contract_map = build_contract_detail_map(tenant, site)

    pair_results = []

    for src_item in src_matches:
        for dst_item in dst_matches:
            pair_results.append(
                analyze_epg_pair(
                    src_item,
                    dst_item,
                    consumers_map,
                    providers_map,
                    contract_map,
                )
            )

    src_to_dst_any = any(item["src_to_dst_allowed"] for item in pair_results)
    dst_to_src_any = any(item["dst_to_src_allowed"] for item in pair_results)
    bidirectional_any = any(item["bidirectional"] for item in pair_results)

    return {
        "tenant": tenant,
        "site": site,
        "src_input": src_subnet,
        "dst_input": dst_subnet,
        "src_match_mode": src_parsed.get("type", ""),
        "dst_match_mode": dst_parsed.get("type", ""),
        "summary": {
            "src_match_count": len(src_matches),
            "dst_match_count": len(dst_matches),
            "src_to_dst_any": src_to_dst_any,
            "dst_to_src_any": dst_to_src_any,
            "bidirectional_any": bidirectional_any,
        },
        "src_matches": src_matches,
        "dst_matches": dst_matches,
        "pair_results": pair_results,
        "limitations": [
            "当前版本基于EPG-BD子网映射+Contract consume/provide关系做策略级初判",
            "当前版本已补充Filter名称与简单服务提示，但仍不是完整ACL仿真",
            "当前版本未纳入Preferred Group、vzAny、Taboo、Service Graph等高级例外逻辑",
            "当前版本更适合Tenant内部业务网段之间的快速可达性初判",
        ],
    }


def subnet_mapping(tenant: str, target: str, site: str = "SH8") -> dict:
    inventory = build_epg_inventory(tenant, site)
    parsed, matches = find_matching_epgs(inventory, target)

    return {
        "tenant": tenant,
        "site": site,
        "target": target,
        "match_mode": parsed.get("type", ""),
        "match_count": len(matches),
        "matches": matches,
        "notes": [
            "This query maps a subnet or host IP to ACI EPGs based on BD subnet configuration and EPG name heuristic.",
            "If no EPG is matched, check whether the subnet is configured under BD or only exists in external routing/L3Out.",
        ],
    }
