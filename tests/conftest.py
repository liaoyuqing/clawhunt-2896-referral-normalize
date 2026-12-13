"""pytest 夹具：内存 SQLite + 固定时钟 + 固定测试密钥。"""

from __future__ import annotations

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


@pytest.fixture()
def engine():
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
