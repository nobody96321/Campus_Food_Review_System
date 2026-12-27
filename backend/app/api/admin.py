from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from app.api.reviews import Db, Page, PageSize, ResourceId
from app.auth import require_admin
from app.errors import ApiError
from app.models import Category, Shop, User, utc_now
from app.services import reviews
from app.services.shops import dump_shop, get_shop_rating, shop_filters, shops_with_ratings


router = APIRouter(prefix="/admin", tags=["管理后台"])
Admin = Annotated[User, Depends(require_admin)]
ShopStatus = Literal["draft", "published", "hidden"]
ShopFilter = Literal["draft", "published", "hidden", "all"]
ReviewFilter = Literal["published", "deleted", "removed", "all"]
CategoryId = Annotated[int, Field(ge=1, le=2**64 - 1)]
Longitude = Annotated[Decimal, Field(ge=-180, le=180, allow_inf_nan=False)]
Latitude = Annotated[Decimal, Field(ge=-90, le=90, allow_inf_nan=False)]
CategoryFilter = Annotated[int | None, Query(ge=1, le=2**64 - 1)]


class ShopPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    category_id: CategoryId | None = None
    name: str | None = Field(default=None, min_length=1, max_length=100)
    address: str | None = Field(default=None, min_length=1, max_length=255)
    business_hours: str | None = Field(default=None, max_length=120)
    lng: Longitude | None = None
    lat: Latitude | None = None
    status: ShopStatus | None = None

    @field_validator("business_hours")
    @classmethod
    def normalize_business_hours(cls, value: str | None) -> str | None:
        return value or None

    @field_validator("lng", "lat")
    @classmethod
    def normalize_coordinate(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return value.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


class ShopInput(ShopPatch):
    category_id: CategoryId
    name: str = Field(min_length=1, max_length=100)
    address: str = Field(min_length=1, max_length=255)
    status: ShopStatus = "draft"

    @model_validator(mode="after")
    def require_both_coordinates(self):
        if (self.lng is None) != (self.lat is None):
            raise ValueError("请同时填写经度和纬度，或同时留空。")
        return self


class ModerationInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    version: int = Field(strict=True, ge=1, le=2**32 - 1)
    reason: str = Field(min_length=1, max_length=255)


def _category(db: Db, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise ApiError(422, "VALIDATION_ERROR", "请选择预置餐饮分类。")
    return category


@router.get("/shops")
def list_shops(
    db: Db,
    _admin: Admin,
    q: Annotated[str | None, Query(max_length=100)] = None,
    category_id: CategoryFilter = None,
    status: ShopFilter | None = None,
    page: Page = 1,
    page_size: PageSize = 10,
):
    filters = shop_filters(q, category_id, None if status == "all" else status)
    return shops_with_ratings(db, filters, page=page, page_size=page_size, include_status=True)


@router.post("/shops", status_code=201)
def create_shop(payload: ShopInput, db: Db, _admin: Admin):
    category = _category(db, payload.category_id)
    shop = Shop(**payload.model_dump())
    db.add(shop)
    db.flush()
    db.commit()
    return dump_shop(shop, category, None, 0, include_status=True)


@router.patch("/shops/{shop_id}")
def update_shop(shop_id: ResourceId, payload: ShopPatch, db: Db, _admin: Admin):
    shop = reviews.get_shop(db, shop_id, lock=True)
    changes = payload.model_dump(exclude_unset=True)
    for field in ("name", "address", "category_id", "status"):
        if field in changes and changes[field] is None:
            raise ApiError(422, "VALIDATION_ERROR", "店铺名称、地址、分类和状态不能为空。")

    merged_fields = {field: getattr(shop, field) for field in ShopInput.model_fields}
    try:
        updated = ShopInput.model_validate({**merged_fields, **changes})
    except ValidationError as exc:
        raise ApiError(422, "VALIDATION_ERROR", "请同时填写有效的经纬度，或同时留空。") from exc

    category = _category(db, updated.category_id)
    for field in changes:
        setattr(shop, field, getattr(updated, field))
    shop.updated_at = utc_now()
    db.flush()
    rating = get_shop_rating(db, shop_id)
    db.commit()
    return dump_shop(shop, category, **rating, include_status=True)


@router.get("/shops/{shop_id}/reviews")
def list_shop_reviews(
    shop_id: ResourceId,
    db: Db,
    _admin: Admin,
    status: ReviewFilter | None = None,
    page: Page = 1,
    page_size: PageSize = 10,
):
    return reviews.list_reviews(
        db,
        shop_id,
        page=page,
        page_size=page_size,
        admin=True,
        status=None if status == "all" else status,
    )


@router.patch("/reviews/{review_id}/moderation")
def moderate_review(review_id: ResourceId, payload: ModerationInput, db: Db, admin: Admin):
    return reviews.remove(db, review_id, admin, payload.version, payload.reason)
