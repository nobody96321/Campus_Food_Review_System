from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Path, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.auth import get_optional_user, require_user
from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.services import media, reviews


router = APIRouter(tags=["点评"])
Db = Annotated[Session, Depends(get_db)]
Viewer = Annotated[User | None, Depends(get_optional_user)]
Author = Annotated[User, Depends(require_user)]
ResourceId = Annotated[int, Path(ge=1, le=2**64 - 1)]
Page = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(ge=1, le=100)]
Rating = Annotated[str, Form(pattern="^[1-5]$")]
Content = Annotated[str, Form()]
NewImages = Annotated[list[UploadFile] | None, File()]
RetainedIds = Annotated[list[int] | None, Form()]
PrivateResponseHeaders = {"Cache-Control": "private, no-store"}


def _review_content(value: str) -> str:
    content = value.strip()
    if not 1 <= len(content) <= 500:
        raise ApiError(422, "VALIDATION_ERROR", "点评正文须在 1 至 500 字之间。")
    return content


@router.get("/shops/{shop_id}/reviews")
def list_reviews(
    shop_id: ResourceId,
    db: Db,
    viewer: Viewer,
    response: Response,
    page: Page = 1,
    page_size: PageSize = 10,
):
    response.headers.update(PrivateResponseHeaders)
    return reviews.list_reviews(db, shop_id, page=page, page_size=page_size, viewer=viewer)


@router.post("/shops/{shop_id}/reviews", status_code=201)
def publish_review(
    shop_id: ResourceId,
    db: Db,
    author: Author,
    rating: Rating,
    content: Content,
    files: NewImages = None,
    retained_image_ids: RetainedIds = None,
):
    content = _review_content(content)
    if retained_image_ids:
        raise ApiError(422, "VALIDATION_ERROR", "新点评只能上传新的图片。")
    images = media.validate_review_images(files or [], [])
    return reviews.publish(db, shop_id, author, int(rating), content, images)


@router.patch("/reviews/{review_id}")
def edit_review(
    review_id: ResourceId,
    db: Db,
    author: Author,
    version: Annotated[int, Form(ge=1, le=2**32 - 1)],
    rating: Rating,
    content: Content,
    files: NewImages = None,
    retained_image_ids: RetainedIds = None,
):
    content = _review_content(content)
    retained = retained_image_ids or []
    images = media.validate_review_images(files or [], retained)
    return reviews.edit(db, review_id, author, version, int(rating), content, retained, images)


@router.delete("/reviews/{review_id}", status_code=204)
def delete_review(
    review_id: ResourceId,
    db: Db,
    author: Author,
    version: Annotated[int, Query(ge=1, le=2**32 - 1)],
):
    reviews.delete(db, review_id, author, version)
    return Response(status_code=204)


@router.get("/review-images/{image_id}", response_class=Response)
def read_review_image(image_id: ResourceId, db: Db):
    image = reviews.public_image(db, image_id)
    data = media.read_image(image.object_key, image.size_bytes)
    return Response(
        content=data,
        media_type=image.mime_type,
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )
