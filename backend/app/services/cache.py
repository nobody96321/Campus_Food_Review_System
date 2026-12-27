import logging
from functools import lru_cache
from json import JSONDecodeError, dumps, loads

from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

from app.config import get_settings


logger = logging.getLogger(__name__)
POPULAR_CACHE_KEY = "campus-food:v1:popular-shop-ids"
POPULAR_LIMIT = 50
POPULAR_TTL_SECONDS = 60


@lru_cache
def redis_client() -> Redis:
    return Redis.from_url(
        get_settings().redis_url,
        decode_responses=True,
        socket_connect_timeout=0.2,
        socket_timeout=0.2,
        retry=Retry(NoBackoff(), 0),
    )


def read_popular_ids() -> tuple[bool, list[int] | None]:
    """Return cache availability and a cached result, where None means a miss."""
    try:
        cached = redis_client().get(POPULAR_CACHE_KEY)
        if cached is None:
            return True, None
        ids = loads(cached)
        if (
            isinstance(ids, list)
            and len(ids) <= POPULAR_LIMIT
            and all(type(value) is int and 0 < value < 2**64 for value in ids)
            and len(set(ids)) == len(ids)
        ):
            return True, ids
        logger.warning("Ignoring invalid popular-shop cache data")
        return True, None
    except RedisError as exc:
        logger.debug("Popular-shop cache read failed (%s); using MySQL", type(exc).__name__)
        return False, None
    except (JSONDecodeError, UnicodeError):
        logger.warning("Ignoring unreadable popular-shop cache data")
        return True, None


def write_popular_ids(ids: list[int]) -> None:
    try:
        redis_client().set(POPULAR_CACHE_KEY, dumps(ids), ex=POPULAR_TTL_SECONDS)
    except RedisError as exc:
        logger.debug("Popular-shop cache refresh failed (%s)", type(exc).__name__)
