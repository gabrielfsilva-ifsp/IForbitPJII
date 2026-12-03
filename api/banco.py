import logging

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, scoped_session, sessionmaker

from api.configuracoes import DATABASE_URL, MYSQL_SSL_CA

logger = logging.getLogger(__name__)


def _connect_args() -> dict:
    args: dict = {
        "init_command": "SET SESSION max_execution_time=10000",
        "read_timeout": 15,
        "write_timeout": 15,
    }
    if MYSQL_SSL_CA:
        args.update(
            {
                "ssl_ca": MYSQL_SSL_CA,
                "ssl_verify_cert": True,
                "ssl_verify_identity": False,
            }
        )
    return args


engine = (
    create_engine(
        DATABASE_URL,
        pool_size=5, max_overflow=5,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_timeout=30,
        connect_args=_connect_args(),
    )
    if DATABASE_URL
    else None
)

Sessao = scoped_session(
    sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
)


class Base(DeclarativeBase):
    pass
