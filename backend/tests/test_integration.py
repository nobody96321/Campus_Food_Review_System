import io
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import delete, select
from sqlalchemy.engine import make_url


if os.environ.get("CAMPUS_RUN_INTEGRATION") != "1":
    pytest.skip("Set CAMPUS_RUN_INTEGRATION=1 to run against a disposable test database", allow_module_level=True)

from app.config import get_settings
from app.db import SessionLocal
from app.errors import ApiError
from app.main import app
from app.models import Review, ReviewImage, Shop, User
from app.security import SESSION_COOKIE, SESSION_ISSUER, hash_password
from app.services import cache, media


settings = get_settings()
db_url = make_url(settings.database_url)
if db_url.get_backend_name() != "mysql" or not (db_url.database or "").startswith("campus_test"):
    pytest.exit("Use a dedicated MySQL integration database named campus_test*.")

ORIGIN = {"Origin": settings.public_origin}
PREFIX = "/api/v1"
PASSWORD = "Local tests 2026"


def api_client() -> TestClient:
    return TestClient(app, base_url="https://localhost/api/v1/", headers=ORIGIN)


def expect(response, status):
    assert response.status_code == status, response.text
    return response.json() if response.content else None


def credentials(username):
    return {"username": username, "password": PASSWORD}


def signup(client, username):
    return expect(client.post("auth/register", json={**credentials(username), "password_confirmation": PASSWORD}), 201)


@pytest.fixture
def clients():
    suffix = uuid4().hex[:12]
    names = [f"admin_{suffix}", f"food_{suffix}", f"guest_{suffix}"]
    title_prefix = f"测试门店 {suffix}"
    with SessionLocal.begin() as db:
        db.add(User(username=names[0], role="admin", password_hash=hash_password(PASSWORD)))

    with api_client() as anon, api_client() as admin, api_client() as author, api_client() as other:
        signup(author, names[1])
        signup(other, names[2])
        for client, name in zip((admin, author, other), names):
            expect(client.post("auth/login", json=credentials(name)), 200)
        try:
            yield anon, admin, author, other, title_prefix
        finally:
            with SessionLocal.begin() as db:
                shop_ids = select(Shop.id).where(Shop.name.startswith(title_prefix, autoescape=True))
                review_ids = select(Review.id).where(Review.shop_id.in_(shop_ids))
                keys = list(db.scalars(select(ReviewImage.object_key).where(ReviewImage.review_id.in_(review_ids))))
                db.execute(delete(ReviewImage).where(ReviewImage.review_id.in_(review_ids)))
                db.execute(delete(Review).where(Review.shop_id.in_(shop_ids)))
                db.execute(delete(Shop).where(Shop.name.startswith(title_prefix, autoescape=True)))
                db.execute(delete(User).where(User.username.in_(names)))
            media.remove_images(keys)


@pytest.fixture
def shop(clients):
    _, admin, _, _, prefix = clients
    category = expect(admin.get("categories"), 200)[0]["id"]
    return create_shop(admin, prefix, category, lng=106.6082, lat=29.5328)


def create_shop(admin, name, category, **fields):
    details = {"name": name, "address": "验收地址", "category_id": category, "status": "published", **fields}
    return expect(admin.post("admin/shops", json=details), 201)


def post_review(client, shop_id, rating=5, **kwargs):
    return client.post(f"shops/{shop_id}/reviews", data={"rating": rating, "content": "  验收点评  "}, **kwargs)


def get_public_image(client, image):
    return client.get(client.base_url.copy_with(path=image["url"]))


def test_auth_validation_cookie_and_expiration(clients):
    anon, admin, author, _, _ = clients
    assert expect(anon.get("auth/me"), 401)["code"] == "LOGIN_REQUIRED"
    assert expect(anon.get("admin/shops"), 403)["code"] == "FORBIDDEN"
    expect(author.get("admin/shops"), 403)
    caller = expect(author.get("auth/me"), 200)
    assert set(caller) == {"id", "username", "role"} and caller["role"] == "user"
    login_details = credentials(caller["username"].upper())
    expect(anon.post("auth/login", headers={"Origin": "https://other.example"}, json=login_details), 403)
    expect(anon.post("auth/register", json={**login_details, "password_confirmation": "mismatch"}), 422)
    expect(anon.post("auth/register", json={**login_details, "password_confirmation": PASSWORD}), 409)
    expect(anon.post("auth/register", json={**login_details, "password_confirmation": PASSWORD, "role": "admin"}), 422)
    login_response = anon.post("auth/login", json=login_details)
    assert expect(login_response, 200) == caller
    cookie = login_response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/api/v1" in cookie
    assert ("; secure" in cookie) == settings.cookie_secure
    with SessionLocal() as db:
        assert db.get(User, caller["id"]).password_hash.startswith("$argon2id$")
    expect(anon.post("auth/logout"), 204)
    expect(anon.get("auth/me"), 401)
    past = datetime.now(timezone.utc) - timedelta(hours=2)
    expired_token = jwt.encode(
        {"iss": SESSION_ISSUER, "sub": str(caller["id"]), "iat": past, "exp": past + timedelta(minutes=30)},
        settings.jwt_secret,
        algorithm="HS256",
    )
    expect(anon.get("auth/me", headers={"Cookie": f"{SESSION_COOKIE}={expired_token}"}), 401)
    assert expect(admin.get("auth/me"), 200)["role"] == "admin"


def test_filter_pagination_map_and_hidden_shop(clients, shop):
    anon, admin, author, _, prefix = clients
    shop_id, category_id = shop["id"], shop["category_id"]
    create_shop(admin, f"{prefix} 无坐标", category_id)
    create_shop(admin, f"{prefix} 草稿", category_id, status="draft", lng=106.6084, lat=29.533)
    query = {"q": prefix, "category_id": category_id, "page_size": 1}
    listing = expect(anon.get("shops", params=query), 200)
    assert listing["total"] == 2 and len(listing["items"]) == 1
    mapped = expect(anon.get("shops", params={**query, "view": "map", "page": 2}), 200)
    assert mapped["matched_total"] == 2 and [item["id"] for item in mapped["items"]] == [shop_id]
    initial = expect(anon.get(f"shops/{shop_id}"), 200)
    assert initial["avg_rating"] is None and initial["review_count"] == 0
    expect(admin.patch(f"admin/shops/{shop_id}", json={"status": "hidden"}), 200)
    assert expect(anon.get("shops", params={**query, "view": "map"}), 200)["items"] == []
    assert expect(anon.get("shops", params=query), 200)["total"] == 1
    expect(anon.get(f"shops/{shop_id}"), 404)
    expect(anon.get(f"shops/{shop_id}/reviews"), 404)
    expect(post_review(author, shop_id), 404)
    expect(admin.patch(f"admin/shops/{shop_id}", json={"status": "published"}), 200)
    expect(anon.get(f"shops/{shop_id}"), 200)


def test_review_versions_ownership_and_reposting(clients, shop):
    anon, admin, author, other, _ = clients
    shop_id = shop["id"]
    expect(post_review(anon, shop_id), 401)
    expect(post_review(admin, shop_id), 403)
    expect(post_review(author, shop_id, 6), 422)
    published = expect(post_review(author, shop_id), 201)["review"]
    review_id = published["id"]
    assert published["version"] == 1 and published["content"] == "验收点评"
    expect(post_review(author, shop_id), 409)
    edit = {"version": 1, "rating": 4, "content": "修改后的验收点评"}
    expect(other.patch(f"reviews/{review_id}", data=edit), 403)
    current = expect(author.patch(f"reviews/{review_id}", data=edit), 200)
    assert current["review"]["version"] == 2 and current["avg_rating"] == 4
    expect(author.patch(f"reviews/{review_id}", data=edit), 409)
    expect(other.delete(f"reviews/{review_id}", params={"version": 2}), 403)
    expect(author.delete(f"reviews/{review_id}", params={"version": 1}), 409)
    expect(author.delete(f"reviews/{review_id}", params={"version": 2}), 204)
    assert expect(anon.get(f"shops/{shop_id}"), 200)["avg_rating"] is None
    reposted = expect(post_review(author, shop_id), 201)["review"]
    assert reposted["id"] == review_id and reposted["version"] == 4


def test_duplicate_parallel_review_uses_one_record(clients, shop):
    anon, _, author, _, _ = clients
    shop_id = shop["id"]
    token = author.cookies.get(SESSION_COOKIE)

    def submit():
        with api_client() as client:
            client.cookies.set(SESSION_COOKIE, token)
            return post_review(client, shop_id).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(lambda _: submit(), range(2)))
    assert sorted(statuses) == [201, 409]
    assert expect(anon.get(f"shops/{shop_id}"), 200)["review_count"] == 1


def test_private_images_moderation_and_score(clients, shop):
    if os.environ.get("CAMPUS_TEST_MINIO") != "1":
        pytest.skip("Set CAMPUS_TEST_MINIO=1 to verify private MinIO")
    media.ensure_bucket()
    anon, admin, author, other, _ = clients
    shop_id = shop["id"]
    buffer = io.BytesIO()
    Image.new("RGB", (12, 10), "green").save(buffer, format="PNG")
    png = buffer.getvalue()
    invalid = [("files", ("bad.png", b"invalid", "image/png"))]
    expect(post_review(author, shop_id, files=invalid), 422)
    image_part = [("files", ("valid.png", png, "image/png"))]
    expect(post_review(author, shop_id, files=image_part * 4), 422)
    first = expect(post_review(author, shop_id, files=image_part * 2), 201)["review"]
    image, retained = first["images"]
    public_image = get_public_image(anon, image)
    assert public_image.status_code == 200 and public_image.content == png
    assert "no-store" in public_image.headers["cache-control"]
    with SessionLocal() as db:
        object_key = db.get(ReviewImage, image["id"]).object_key
    with pytest.raises(media.S3Error, match="AccessDenied"):
        from minio import Minio

        reader = Minio(settings.minio_endpoint, secure=settings.minio_secure)
        reader.get_object(settings.minio_bucket, object_key)

    reviewed = expect(author.patch(f"reviews/{first['id']}", data={
        "rating": 5, "content": "换图后的点评", "version": first["version"], "retained_image_ids": retained["id"],
    }, files=image_part), 200)["review"]
    expect(get_public_image(anon, image), 404)
    assert reviewed["images"][0]["id"] == retained["id"]
    expect(post_review(other, shop_id, rating=3), 201)
    detail = expect(anon.get(f"shops/{shop_id}"), 200)
    assert (detail["avg_rating"], detail["review_count"]) == (4, 2)
    moderation = {"version": reviewed["version"], "reason": "验收用下架原因"}
    expect(other.patch(f"admin/reviews/{first['id']}/moderation", json=moderation), 403)
    expect(admin.patch(f"admin/reviews/{first['id']}/moderation", json=moderation), 200)
    expect(admin.patch(f"admin/reviews/{first['id']}/moderation", json=moderation), 409)
    expect(get_public_image(anon, retained), 404)
    assert expect(post_review(author, shop_id), 409)["code"] == "REVIEW_BLOCKED"
    detail = expect(anon.get(f"shops/{shop_id}"), 200)
    assert (detail["avg_rating"], detail["review_count"]) == (3, 1)
    records = expect(admin.get(f"admin/shops/{shop_id}/reviews", params={"status": "removed"}), 200)["items"]
    assert records[0]["moderation_reason"] == moderation["reason"]


def test_storage_failure_leaves_no_review(clients, shop, monkeypatch):
    anon, _, author, _, _ = clients
    shop_id = shop["id"]
    buffer = io.BytesIO()
    Image.new("RGB", (5, 5)).save(buffer, format="JPEG")

    def unavailable(*_):
        raise ApiError(503, "IMAGE_STORAGE_UNAVAILABLE", "测试图片服务中断")

    monkeypatch.setattr(media, "put_image", unavailable)
    monkeypatch.setattr(media, "remove_images", lambda _keys: None)
    expect(post_review(author, shop_id, files=[("files", ("sample.jpg", buffer.getvalue(), "image/jpeg"))]), 503)
    assert expect(anon.get(f"shops/{shop_id}"), 200)["review_count"] == 0
    expect(post_review(author, shop_id), 201)


def test_list_falls_back_when_cache_is_unreachable(clients, shop, monkeypatch):
    anon, admin, author, _, _ = clients
    shop_id = shop["id"]
    from redis import Redis

    with Redis.from_url("redis://127.0.0.1:1/0", socket_connect_timeout=0.1, retry=cache.Retry(cache.NoBackoff(), 0)) as stopped:
        monkeypatch.setattr(cache, "redis_client", lambda: stopped)
        expect(post_review(author, shop_id), 201)
        listing = expect(anon.get("shops", params={"page_size": 100}), 200)
        assert any(item["id"] == shop_id and item["review_count"] == 1 for item in listing["items"])
        expect(admin.patch(f"admin/shops/{shop_id}", json={"status": "hidden"}), 200)
        listing = expect(anon.get("shops", params={"page_size": 100}), 200)
        assert all(item["id"] != shop_id for item in listing["items"])
