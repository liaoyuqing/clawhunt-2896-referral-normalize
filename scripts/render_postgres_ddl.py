"""离线渲染 PostgreSQL 16 的升级 DDL，不需要数据库连接。

做法：把环境变量 DATABASE_URL 指向一个 PostgreSQL 连接串，再用 alembic 的
--sql 离线模式生成静态 SQL；输出的每一行都可与迁移脚本逐条对照。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OFFLINE_URL = os.environ.get(
    "REFERRAL_OFFLINE_PG_URL",
    "postgresql+psycopg://referral_app@db.example.internal:5432/referral",
)


def main() -> int:
    env = dict(os.environ)
    env["DATABASE_URL"] = OFFLINE_URL
    env["PYTHONIOENCODING"] = "utf-8"
    print("$ DATABASE_URL=" + OFFLINE_URL + " python -m alembic upgrade head --sql")
    completed = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    sys.stdout.write(completed.stdout)
    sys.stderr.write(completed.stderr)
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
