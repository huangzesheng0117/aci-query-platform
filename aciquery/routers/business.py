from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from aciquery.services.contract_service import contract_detail, contract_usage, list_contracts
from aciquery.services.endpoint_service import (
    get_endpoint_by_ip,
    get_endpoint_by_mac,
    get_endpoints_by_interface,
)
from aciquery.services.filter_service import filter_detail
from aciquery.services.policy_service import subnet_mapping, subnet_reachability

router = APIRouter(prefix="/api")


@router.get("/endpoint/by-ip")
def endpoint_by_ip(ip: str = Query(...), site: str = Query("SH8")):
    try:
        return get_endpoint_by_ip(ip, site)
    except Exception as e:
        if hasattr(e, "status_code"):
            raise
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.get("/endpoint/by-mac")
def endpoint_by_mac(mac: str = Query(...), site: str = Query("SH8")):
    try:
        return get_endpoint_by_mac(mac, site)
    except Exception as e:
        if hasattr(e, "status_code"):
            raise
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.get("/endpoint/by-interface")
def endpoint_by_interface(
    device_name: str = Query(..., min_length=1, max_length=128),
    interface_name: str = Query(..., min_length=1, max_length=128),
    site: str = Query("SH8"),
):
    try:
        return get_endpoints_by_interface(device_name, interface_name, site)
    except Exception as e:
        if hasattr(e, "status_code"):
            raise
        return JSONResponse(
            status_code=500,
            content={"status": "error", "detail": str(e)},
        )


@router.get("/contracts")
def contracts(tenant: str = Query(...), site: str = Query("SH8")):
    try:
        return list_contracts(tenant, site)
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.get("/contracts/{tenant}/{contract}")
def get_contract_detail(tenant: str, contract: str, site: str = Query("SH8")):
    try:
        return contract_detail(tenant, contract, site)
    except Exception as e:
        if hasattr(e, "status_code"):
            raise
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.get("/contracts/{tenant}/{contract}/usage")
def get_contract_usage(tenant: str, contract: str, site: str = Query("SH8")):
    try:
        return contract_usage(tenant, contract, site)
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.get("/reachability/subnets")
def get_subnet_reachability(
    tenant: str = Query(...),
    src_subnet: str = Query(...),
    dst_subnet: str = Query(...),
    site: str = Query("SH8"),
):
    try:
        return subnet_reachability(tenant, src_subnet, dst_subnet, site)
    except Exception as e:
        if hasattr(e, "status_code"):
            raise
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.get("/mapping/subnet")
def get_subnet_mapping(
    tenant: str = Query(...),
    target: str = Query(...),
    site: str = Query("SH8"),
):
    try:
        return subnet_mapping(tenant, target, site)
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.get("/filters/{tenant}/{filter_name}")
def get_filter_detail(tenant: str, filter_name: str, site: str = Query("SH8")):
    try:
        return filter_detail(tenant, filter_name, site)
    except Exception as e:
        if hasattr(e, "status_code"):
            raise
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})
