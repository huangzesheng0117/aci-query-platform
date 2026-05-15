from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

router = APIRouter()
templates = Jinja2Templates(directory="/opt/aci-query/app/templates")


@router.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@router.get("/query", response_class=HTMLResponse)
def query_page(request: Request):
    return templates.TemplateResponse("query.html", {"request": request})


@router.get("/system", response_class=HTMLResponse)
def system_page(request: Request):
    return templates.TemplateResponse("system.html", {"request": request})
