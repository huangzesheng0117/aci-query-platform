from fastapi import APIRouter, HTTPException, Query

from aciquery.services.contract_service import contract_detail, contract_usage, list_contracts
from aciquery.services.endpoint_service import get_endpoint_by_ip, get_endpoint_by_mac
from aciquery.services.policy_service import subnet_reachability

router = APIRouter(prefix="/api/ai")


@router.get("/capabilities")
def ai_capabilities():
    return {
        "name": "ACI Query Platform AI API",
        "version": "v1",
        "description": "Unified API wrapper for external systems or AI agents.",
        "supported_intents": [
            {"intent": "endpoint_by_ip", "required_params": ["ip"]},
            {"intent": "endpoint_by_mac", "required_params": ["mac"]},
            {"intent": "contract_list", "required_params": ["tenant"]},
            {"intent": "contract_detail", "required_params": ["tenant", "contract"]},
            {"intent": "contract_usage", "required_params": ["tenant", "contract"]},
            {"intent": "subnet_reachability", "required_params": ["tenant", "src_subnet", "dst_subnet"]},
        ],
    }


@router.get("/query")
def ai_query(
    intent: str = Query(...),
    tenant: str = Query("YW"),
    ip: str = Query(""),
    mac: str = Query(""),
    contract: str = Query(""),
    src_subnet: str = Query(""),
    dst_subnet: str = Query(""),
    site: str = Query("SH8"),
):
    intent = intent.strip()

    if intent == "endpoint_by_ip":
        if not ip:
            raise HTTPException(status_code=400, detail="missing required parameter: ip")
        return get_endpoint_by_ip(ip, site)

    if intent == "endpoint_by_mac":
        if not mac:
            raise HTTPException(status_code=400, detail="missing required parameter: mac")
        return get_endpoint_by_mac(mac, site)

    if intent == "contract_list":
        if not tenant:
            raise HTTPException(status_code=400, detail="missing required parameter: tenant")
        return list_contracts(tenant, site)

    if intent == "contract_detail":
        if not tenant or not contract:
            raise HTTPException(status_code=400, detail="missing required parameter: tenant or contract")
        return contract_detail(tenant, contract, site)

    if intent == "contract_usage":
        if not tenant or not contract:
            raise HTTPException(status_code=400, detail="missing required parameter: tenant or contract")
        return contract_usage(tenant, contract, site)

    if intent == "subnet_reachability":
        if not tenant or not src_subnet or not dst_subnet:
            raise HTTPException(status_code=400, detail="missing required parameter: tenant, src_subnet or dst_subnet")
        return subnet_reachability(tenant, src_subnet, dst_subnet, site)

    raise HTTPException(status_code=400, detail=f"unsupported intent: {intent}")
