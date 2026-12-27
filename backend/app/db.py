from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


url = make_url(get_settings().database_url)
backend = url.get_backend_name()
options = {"pool_pre_ping": True}
if backend == "mysql":
    options.update(isolation_level="READ COMMITTED", pool_recycle=1800)

engine = create_engine(url, **options)


@event.listens_for(engine, "connect")
def configure_connection(connection, _record) -> None:
    if backend in {"mysql", "sqlite"}:
        cursor = connection.cursor()
        try:
            if backend == "mysql":
                cursor.execute("SET time_zone = '+00:00'")
            else:
                cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
