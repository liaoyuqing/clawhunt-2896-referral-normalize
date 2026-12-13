"""打印当前环境变量装配出的运行配置（不打印密钥本体，只打印是否配置）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from referral_normalize.config import (  # noqa: E402
    PROTECTION_DAYS_ENV,
    PROTECTION_EXTENSION_DAYS_ENV,
    RULE_VERSION_ENV,
    ReferralSettings,
)
from referral_normalize.phone import HMAC_ENV, MIN_KEY_BYTES  # noqa: E402


def main() -> int:
    settings = ReferralSettings.from_env()
    key = settings.phone_hmac_key or ""
    print("env_names=" + ",".join([PROTECTION_DAYS_ENV, PROTECTION_EXTENSION_DAYS_ENV, RULE_VERSION_ENV, HMAC_ENV]))
    print("protection_days=" + str(settings.protection_days))
    print("protection_extension_days=" + str(settings.protection_extension_days))
    print("rule_version=" + settings.rule_version)
    print("suffix_table_version=" + settings.suffix_table.version)
    print("suffix_count=" + str(len(settings.suffix_table.suffixes)))
    print("suffixes_ordered=" + "|".join(settings.suffix_table.ordered()))
    print("hmac_key_configured=" + ("yes" if key else "no"))
    print("hmac_key_min_bytes=" + str(MIN_KEY_BYTES))
    print("hmac_key_long_enough=" + ("yes" if len(key.encode()) >= MIN_KEY_BYTES else "no"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
