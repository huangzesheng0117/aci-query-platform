from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse

from aciquery.clients.apic_pool import get_apic_site_status, reset_apic_site_state
from aciquery.core.config import settings

router = APIRouter(prefix="/api/apic/sites")


@router.get("/status")
def apic_sites_status():
    try:
        return {
            "status": "ok",
            "default_site": settings.APIC_DEFAULT_SITE,
            "sites": {
                "SH8": get_apic_site_status("SH8"),
                "SH16": get_apic_site_status("SH16"),
            },
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


@router.post("/reset")
def apic_sites_reset(site: str = Query("ALL")):
    try:
        site = str(site or "ALL").strip().upper()

        if site == "ALL":
            reset_apic_site_state("SH8")
            reset_apic_site_state("SH16")
        elif site in ("SH8", "SH16"):
            reset_apic_site_state(site)
        else:
            raise HTTPException(status_code=400, detail=f"unsupported site: {site}")

        return {
            "status": "ok",
            "reset_site": site,
            "sites": {
                "SH8": get_apic_site_status("SH8"),
                "SH16": get_apic_site_status("SH16"),
            },
        }
    except HTTPException:
        raise
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})
