from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = Field(repr=False)
    redis_url: str = Field(default="redis://127.0.0.1:6379/0", repr=False)
    minio_endpoint: str = "127.0.0.1:9000"
    minio_access_key: str = Field(repr=False, min_length=3)
    minio_secret_key: str = Field(repr=False, min_length=8)
    minio_bucket: str = "campus-review-images"
    minio_secure: bool = False
    jwt_secret: str = Field(repr=False, min_length=32)
    session_minutes: int = Field(default=60, ge=5, le=120)
    public_origin: str = "http://localhost:5173"
    cookie_secure: bool = True
    admin_username: str = "admin"
    admin_password: str = Field(default="", repr=False)

    @field_validator("public_origin")
    @classmethod
    def validate_origin(cls, value: str) -> str:
        raw = value.strip().removesuffix("/")
        origin = urlsplit(raw)
        if (
            origin.scheme not in {"https", "http"}
            or not origin.hostname
            or origin.username is not None
            or origin.path or origin.query or origin.fragment
        ):
            raise ValueError("PUBLIC_ORIGIN 须是浏览器可访问的站点来源，例如 https://example.edu.cn")
        default_port = 443 if origin.scheme == "https" else 80
        host = origin.hostname
        if ":" in host:
            host = f"[{host}]"
        port = f":{origin.port}" if origin.port not in {None, default_port} else ""
        return f"{origin.scheme}://{host}{port}"

    @model_validator(mode="after")
    def validate_secure_cookie(self) -> "Settings":
        local_hosts = {"localhost", "127.0.0.1", "::1"}
        origin = urlsplit(self.public_origin)
        if origin.hostname not in local_hosts and (origin.scheme != "https" or not self.cookie_secure):
            raise ValueError("公网入口需要 HTTPS 和 COOKIE_SECURE=true")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
