from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Category
from app.services.shops import public_shop, public_shops


router = APIRouter(tags=["店铺查询"])
Db = Annotated[Session, Depends(get_db)]
ResourceId = Annotated[int, Path(ge=1, le=2**64 - 1)]


@router.get("/categories")
def categories(db: Db) -> list[dict]:
    rows = db.scalars(select(Category).order_by(Category.sort_order, Category.id))
    return [{"id": row.id, "name": row.name} for row in rows]


@router.get("/shops")
def shops(
    db: Db,
    q: Annotated[str | None, Query(max_length=100)] = None,
    category_id: Annotated[int | None, Query(ge=1, le=2**64 - 1)] = None,
    view: Literal["list", "map"] = "list",
    page: Annotated[int, Query(ge=1, le=2**31 - 1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
) -> dict:
    return public_shops(db, q, category_id, view, page, page_size)


@router.get("/shops/{id}")
def shop_detail(id: ResourceId, db: Db) -> dict:
    return public_shop(db, id)
