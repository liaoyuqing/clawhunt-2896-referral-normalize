"""数据库基类与统一业务字段：id / org_id / site_id / 时间戳 / 软删除。"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Engine, Uuid, create_engine, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.types import TypeDecorator

from .ddl import guard_statements


def utcnow() -> datetime:
    """统一的服务端时钟（UTC，带时区）。"""
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """始终以 UTC 读写的时间列：SQLite 丢失时区时补回 UTC，PostgreSQL 原样保留。"""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class Base(DeclarativeBase):
    """声明式基类。"""


class UuidPrimaryKeyMixin:
    """UUID 主键，由应用侧生成，便于跨库与幂等重放。"""

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )


class OrgScopedMixin:
    """组织与站点归属：所有查询都必须带 org_id 过滤。"""

    org_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    site_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class AuditMixin:
    """创建/更新时间与创建人。"""

    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class SoftDeleteMixin:
    """软删除：deleted_at 非空即视为已删除。"""

    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def soft_delete(self, at: datetime | None = None) -> None:
        self.deleted_at = at or utcnow()


class BusinessColumns(UuidPrimaryKeyMixin, OrgScopedMixin, AuditMixin, SoftDeleteMixin):
    """业务表统一字段集合，后续工单的表可直接复用。"""


def make_engine(url: str, *, echo: bool = False) -> Engine:
    """按连接串建引擎；连接串只来自环境变量。"""
    return create_engine(url, echo=echo, future=True, pool_pre_ping=True)


def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


def install_guards(engine: Engine) -> None:
    """在该引擎的库上安装不可变字段触发器（与迁移同一份 DDL）。"""
    statements = guard_statements(engine.dialect.name)
    if not statements:
        return
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))


def create_schema(engine: Engine) -> None:
    """测试与本地演示建表：metadata.create_all 后再装触发器。"""
    from . import models  # noqa: F401  确保模型已注册到 metadata

    Base.metadata.create_all(engine)
    install_guards(engine)
