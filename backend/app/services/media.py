from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
import logging
from uuid import uuid4

from fastapi import UploadFile
from minio import Minio
from minio.error import MinioException, S3Error
from PIL import Image, UnidentifiedImageError
from urllib3 import PoolManager, Retry, Timeout
from urllib3.exceptions import HTTPError

from app.config import get_settings
from app.errors import ApiError


logger = logging.getLogger(__name__)
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000
MAX_IMAGES = 3
FORMATS = {"JPEG": ("image/jpeg", "jpg"), "PNG": ("image/png", "png")}
STORAGE_ERRORS = (MinioException, HTTPError, OSError, ValueError)


@dataclass(frozen=True)
class ValidatedImage:
    data: bytes
    mime_type: str
    extension: str


def validate_review_images(
    files: list[UploadFile], retained_ids: list[int]
) -> list[ValidatedImage]:
    if len(files) + len(retained_ids) > MAX_IMAGES:
        raise ApiError(422, "VALIDATION_ERROR", "每条点评最多保留三张图片。")
    if any(image_id < 1 for image_id in retained_ids) or len(set(retained_ids)) != len(retained_ids):
        raise ApiError(422, "VALIDATION_ERROR", "请检查需要保留的图片。")
    return [validate_image(upload) for upload in files]


def validate_image(upload: UploadFile) -> ValidatedImage:
    data = upload.file.read(MAX_IMAGE_BYTES + 1)
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise ApiError(422, "VALIDATION_ERROR", "单张图片的大小须大于 0 且不超过 5 MB。")

    try:
        with Image.open(BytesIO(data), formats=tuple(FORMATS)) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise ApiError(422, "VALIDATION_ERROR", "图片像素过多，请缩小后重试。")
            mime_type, extension = FORMATS[image.format]
            image.verify()
        with Image.open(BytesIO(data), formats=tuple(FORMATS)) as image:
            image.load()
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ApiError(422, "VALIDATION_ERROR", "请选择有效的 JPG 或 PNG 图片。") from exc

    return ValidatedImage(data, mime_type, extension)


@lru_cache
def client() -> Minio:
    settings = get_settings()
    transport = PoolManager(
        timeout=Timeout(connect=2, read=8),
        retries=Retry(total=1, backoff_factor=0.2),
    )
    return Minio(
        settings.minio_endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        secure=settings.minio_secure,
        http_client=transport,
    )


def ensure_bucket() -> None:
    bucket = get_settings().minio_bucket
    storage = client()
    if not storage.bucket_exists(bucket):
        try:
            storage.make_bucket(bucket)
        except S3Error as exc:
            if exc.code != "BucketAlreadyOwnedByYou":
                raise
    # Empty policy leaves access restricted to service credentials.
    storage.delete_bucket_policy(bucket)


def new_object_key(image: ValidatedImage) -> str:
    return f"reviews/{uuid4().hex}.{image.extension}"


def _storage_unavailable(exc: Exception) -> ApiError:
    logger.warning("Review image storage operation failed (%s)", type(exc).__name__)
    return ApiError(503, "IMAGE_STORAGE_UNAVAILABLE", "图片服务暂时不可用，请稍后重试。")


def put_image(key: str, image: ValidatedImage) -> None:
    try:
        client().put_object(
            get_settings().minio_bucket,
            key,
            BytesIO(image.data),
            length=len(image.data),
            content_type=image.mime_type,
        )
    except STORAGE_ERRORS as exc:
        raise _storage_unavailable(exc) from exc


def read_image(key: str, size: int) -> bytes:
    try:
        response = client().get_object(get_settings().minio_bucket, key)
        try:
            result = response.read(size + 1)
        finally:
            response.close()
            response.release_conn()
    except S3Error as exc:
        if exc.code in {"NoSuchKey", "NoSuchObject"}:
            raise ApiError(404, "IMAGE_NOT_FOUND", "图片不存在或已下架。") from exc
        raise _storage_unavailable(exc) from exc
    except STORAGE_ERRORS as exc:
        raise _storage_unavailable(exc) from exc

    if len(result) != size:
        logger.warning("Review image object size does not match its database reference")
        raise ApiError(503, "IMAGE_STORAGE_UNAVAILABLE", "图片暂时无法读取，请稍后重试。")
    return result


def remove_images(keys: list[str]) -> None:
    for key in keys:
        try:
            client().remove_object(get_settings().minio_bucket, key)
        except STORAGE_ERRORS as exc:
            logger.warning("Could not remove unreferenced review image %s (%s)", key, type(exc).__name__)
