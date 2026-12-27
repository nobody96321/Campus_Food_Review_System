from unicodedata import category

from pydantic import BaseModel, ConfigDict, Field, field_validator


def normalize_username(value: str) -> str:
    name = value.strip()
    if not 1 <= len(name) <= 32 or any(category(character) in {"Cc", "Cf", "Cs"} for character in name):
        raise ValueError("用户名须为 1 至 32 个字符，且不能包含不可见控制字符。")
    return name


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str
    password: str = Field(min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def clean_username(cls, value: str) -> str:
        return normalize_username(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if any(category(character) == "Cs" for character in value):
            raise ValueError("密码包含无效字符。")
        return value


class RegisterInput(LoginInput):
    password: str = Field(min_length=8, max_length=128)
    password_confirmation: str = Field(min_length=1, max_length=128)


class RegisteredUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str


class SessionUser(RegisteredUser):
    role: str
