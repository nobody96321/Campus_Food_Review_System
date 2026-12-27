import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException


logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def error_response(status: int, code: str, message: str, headers: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"code": code, "message": message},
        headers={**(headers or {}), "Cache-Control": "no-store"},
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(_request: Request, exc: ApiError):
        return error_response(exc.status_code, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError):
        error = exc.errors()[0]
        raw = error.get("msg", "")
        field = str(error["loc"][-1]) if error.get("loc") else ""
        messages = {
            "username": "用户名格式有误，长度须为 1 至 32 个字符。",
            "password": "注册密码须为 8 至 128 个字符。",
            "password_confirmation": "请输入确认密码。",
            "rating": "请选择 1 至 5 星整数评分。",
            "content": "点评正文须在 1 至 500 字之间。",
            "version": "请提供有效的点评版本。",
            "retained_image_ids": "请检查需要保留的图片。",
            "page": "请输入有效的页码。",
            "page_size": "每页条数须在 1 至 100 之间。",
        }
        message = messages.get(field, "请求参数格式有误，请检查后重试。")
        if raw.startswith("Value error, "):
            message = raw.removeprefix("Value error, ")
        return error_response(422, "VALIDATION_ERROR", message)

    @app.exception_handler(HTTPException)
    async def handle_http_error(_request: Request, exc: HTTPException):
        codes = {
            400: ("BAD_REQUEST", "请求格式有误。"),
            404: ("NOT_FOUND", "请求的内容不存在。"),
            405: ("METHOD_NOT_ALLOWED", "该接口不支持此请求方法。"),
        }
        code, message = codes.get(exc.status_code, ("REQUEST_FAILED", "暂时无法处理请求。"))
        return error_response(exc.status_code, code, message, exc.headers)

    @app.exception_handler(SQLAlchemyError)
    async def handle_database_error(request: Request, exc: SQLAlchemyError):
        logger.error("Database error on %s %s (%s)", request.method, request.url.path, type(exc).__name__)
        return error_response(503, "DATABASE_UNAVAILABLE", "数据库暂时不可用，请稍后重试。")

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        logger.error("Unhandled error on %s %s (%s)", request.method, request.url.path, type(exc).__name__)
        return error_response(500, "INTERNAL_ERROR", "服务暂时无法处理请求，请稍后重试。")
