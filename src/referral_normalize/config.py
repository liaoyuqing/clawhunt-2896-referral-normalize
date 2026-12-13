"""运行期配置：一律从环境变量读取，不在代码里写死密钥与业务阈值。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from .suffixes import SuffixTable, cached_suffix_table

PROTECTION_DAYS_ENV = "REFERRAL_PROTECTION_DAYS"
PROTECTION_EXTENSION_DAYS_ENV = "REFERRAL_PROTECTION_EXTENSION_DAYS"
RULE_VERSION_ENV = "REFERRAL_RULE_VERSION"
DEFAULT_PROTECTION_DAYS = 90
DEFAULT_EXTENSION_DAYS = 30
DEFAULT_RULE_VERSION = "rules-2026.12"


def _int_env(name: str, fallback: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return fallback
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ValueError("环境变量 " + name + " 必须是整数") from exc
    if value <= 0:
        raise ValueError("环境变量 " + name + " 必须为正整数")
    return value


@dataclass(frozen=True)
class ReferralSettings:
    """报备受理相关阈值与密钥引用。"""

    protection_days: int = DEFAULT_PROTECTION_DAYS
    protection_extension_days: int = DEFAULT_EXTENSION_DAYS
    rule_version: str = DEFAULT_RULE_VERSION
    phone_hmac_key: str | None = None
    suffix_table: SuffixTable = field(default_factory=cached_suffix_table)

    @classmethod
    def from_env(
        cls,
        *,
        phone_hmac_key: str | None = None,
        suffix_table: SuffixTable | None = None,
    ) -> "ReferralSettings":
        """按环境变量装配配置；密钥也可由调用方显式传入（测试与任务调度）。"""
        return cls(
            protection_days=_int_env(PROTECTION_DAYS_ENV, DEFAULT_PROTECTION_DAYS),
            protection_extension_days=_int_env(
                PROTECTION_EXTENSION_DAYS_ENV, DEFAULT_EXTENSION_DAYS
            ),
            rule_version=os.environ.get(RULE_VERSION_ENV) or DEFAULT_RULE_VERSION,
            phone_hmac_key=phone_hmac_key or os.environ.get("REFERRAL_PHONE_HMAC_KEY"),
            suffix_table=suffix_table or cached_suffix_table(),
        )
