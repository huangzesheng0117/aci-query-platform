from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from aciquery.services.debug_service import debug_allowed_classes, debug_raw_class, debug_raw_mo

router = APIRouter(prefix="/api/debug")


@router.get("/classes")
def get_debug_allowed_classes():
    return debug_allowed_classes()


@router.get("/raw/class")
def get_debug_raw_class(
    class_name: str = Query(...),
    tenant: str = Query(""),
    page_size: int = Query(10, ge=1, le=100),
    page: int = Query(0, ge=0, le=1000),
    query_target_filter: str = Query(""),
    site: str = Query("SH8"),
):
    try:
        return debug_raw_class(class_name, tenant, page_size, page, query_target_filter, site)
    except Exception as e:
        if hasattr(e, "status_code"):
            raise
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.get("/raw/mo")
def get_debug_raw_mo(
    dn: str = Query(...),
    rsp_subtree: str = Query("children"),
    rsp_subtree_class: str = Query(""),
    query_target: str = Query(""),
    target_subtree_class: str = Query(""),
    site: str = Query("SH8"),
):
    try:
        return debug_raw_mo(dn, rsp_subtree, rsp_subtree_class, query_target, target_subtree_class, site)
    except Exception as e:
        if hasattr(e, "status_code"):
            raise
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})
