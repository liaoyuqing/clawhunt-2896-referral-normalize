"""pytest 夹具：默认内存 SQLite；DATABASE_URL 指向 PostgreSQL 时改用真实 PostgreSQL + 固定时钟 + 固定测试密钥。"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import referral_normalize  # noqa: E402,F401  导入即注册 ORM 不可变字段守卫
from referral_normalize.config import ReferralSettings  # noqa: E402
from referral_normalize.crypto import EnvelopeCipher  # noqa: E402
from referral_normalize.db import create_schema  # noqa: E402
from referral_normalize.service import ReferralService  # noqa: E402
from referral_normalize.suffixes import load_suffix_table  # noqa: E402

PHONE_KEY = "test-only-phone-hmac-key-2026"
ENC_KEY = "test-only-envelope-key-2026"
FIXED_NOW = datetime(2026, 12, 13, 2, 0, tzinfo=timezone.utc)
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
POSTGRES_URL = DATABASE_URL if DATABASE_URL.startswith("postgresql") else None


def _reset_postgres_schema(url: str) -> None:
    """清掉专用 PostgreSQL 测试库里本项目的表与触发器函数，让每个用例从干净状态开始。"""
    admin = create_engine(url, future=True)
    try:
        with admin.begin() as connection:
            connection.exec_driver_sql(
                "DROP TABLE IF EXISTS prospect_keys, referral_reports, alembic_version CASCADE"
            )
            connection.exec_driver_sql(
                "DROP FUNCTION IF EXISTS referral_reports_immutable_guard() CASCADE"
            )
    finally:
        admin.dispose()


@pytest.fixture()
def engine():
    if POSTGRES_URL:
        _reset_postgres_schema(POSTGRES_URL)
        engine = create_engine(POSTGRES_URL, future=True)
        create_schema(engine)
        yield engine
        engine.dispose()
        return
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    create_schema(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def session(engine):
    with Session(engine, future=True) as session:
        yield session


@pytest.fixture()
def settings():
    return ReferralSettings(
        protection_days=90,
        protection_extension_days=30,
        rule_version="rules-2026.12",
        phone_hmac_key=PHONE_KEY,
        suffix_table=load_suffix_table(),
    )


@pytest.fixture()
def cipher():
    return EnvelopeCipher(ENC_KEY)


@pytest.fixture()
def clock():
    return lambda: FIXED_NOW


@pytest.fixture()
def service(session, settings, cipher, clock):
    return ReferralService(session, settings, cipher=cipher, clock=clock)


@pytest.fixture()
def org_id() -> uuid.UUID:
    return uuid.UUID("37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0001")
