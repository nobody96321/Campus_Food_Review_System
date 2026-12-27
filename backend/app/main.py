from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import admin, auth, reviews, shops
from app.config import get_settings
from app.db import get_db
from app.errors import error_response, register_error_handlers


API_PREFIX = "/api/v1"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

app = FastAPI(
    title="校园周边美食与店铺点评系统",
    version="1.0.0",
    docs_url=f"{API_PREFIX}/docs",
    redoc_url=None,
    openapi_url=f"{API_PREFIX}/openapi.json",
)
register_error_handlers(app)


@app.middleware("http")
async def check_site_origin(request: Request, call_next):
    is_api = request.url.path == API_PREFIX or request.url.path.startswith(f"{API_PREFIX}/")
    if is_api and request.method not in SAFE_METHODS:
        if request.headers.get("origin") != get_settings().public_origin:
            return error_response(403, "ORIGIN_FORBIDDEN", "请求来源不受信任，请从系统页面提交。")

    response = await call_next(request)
    if is_api:
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
    return response


api = APIRouter(prefix=API_PREFIX)


@api.get("/health", tags=["运行状态"])
def health(db: Annotated[Session, Depends(get_db)]):
    db.execute(text("SELECT 1 FROM categories LIMIT 1"))
    return {"status": "ok"}


for router in (auth.router, shops.router, reviews.router, admin.router):
    api.include_router(router)
app.include_router(api)
