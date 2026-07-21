import ipaddress
import re
from typing import Tuple


def parse_cep_dn(dn: str) -> Tuple[str, str, str]:
    m = re.search(r"uni/tn-([^/]+)/ap-([^/]+)/epg-([^/]+)/cep-", dn)
    if not m:
        return "", "", ""
    return m.group(1), m.group(2), m.group(3)


def parse_epg_dn(dn: str) -> Tuple[str, str]:
    m = re.search(r"/ap-([^/]+)/epg-([^/]+)$", dn)
    if not m:
        return "", ""
    return m.group(1), m.group(2)


def parse_path_dn(path_dn: str) -> Tuple[str, str]:
    if not path_dn:
        return "", ""

    m = re.search(r"paths-([0-9]+)/pathep-\[(.+)\]", path_dn)
    if m:
        return m.group(1), m.group(2)

    m = re.search(r"protpaths-([0-9]+-[0-9]+)/pathep-\[(.+)\]", path_dn)
    if m:
        return m.group(1), m.group(2)

    return "", ""


def normalize_subnet_value(raw_value: str) -> str:
    raw_value = str(raw_value).strip()
    if not raw_value:
        return ""

    try:
        return str(ipaddress.ip_interface(raw_value).network)
    except Exception:
        try:
            return str(ipaddress.ip_network(raw_value, strict=False))
        except Exception:
            return ""


def normalize_input_target(value: str) -> dict:
    value = str(value).strip()
    if not value:
        raise ValueError("empty input")

    if "/" in value:
        net = ipaddress.ip_network(value, strict=False)
        return {
            "type": "subnet",
            "input": value,
            "network": str(net),
            "network_address": str(net.network_address),
        }

    ip_obj = ipaddress.ip_address(value)
    return {
        "type": "host",
        "input": value,
        "ip": str(ip_obj),
    }


def normalize_interface_name(value: str) -> str:
    raw = str(value or "").strip()
    if not raw:
        raise ValueError("interface_name is required")

    compact = re.sub(r"\s+", "", raw)
    lowered = compact.lower()

    physical_match = re.fullmatch(r"(?:ethernet|eth)(\d+(?:/\d+){1,2})", lowered)
    if physical_match:
        return f"eth{physical_match.group(1)}"

    port_channel_match = re.fullmatch(r"(?:port-channel|portchannel|po)(\d+)", lowered)
    if port_channel_match:
        return f"po{port_channel_match.group(1)}"

    if not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,128}", raw):
        raise ValueError(
            "invalid interface_name; use Ethernet1/1, Eth1/1, Port-channel8, po8 "
            "or an ACI bundle policy-group name"
        )

    return raw
