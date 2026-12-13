"""公司名称后缀表的加载：默认内置 JSON，可用环境变量指向自定义表。"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DEFAULT_SUFFIX_FILE = Path(__file__).with_name("company_suffixes.json")
SUFFIX_CONFIG_ENV = "REFERRAL_SUFFIX_CONFIG"


@dataclass(frozen=True)
class SuffixTable:
    """后缀表：version 用于审计，suffixes 为待剥离后缀。"""

    version: str
    suffixes: tuple[str, ...]

    def ordered(self) -> tuple[str, ...]:
        """按长度倒序匹配，保证「有限责任公司」先于「公司」被剥离。"""
        return tuple(sorted(self.suffixes, key=len, reverse=True))


def load_suffix_table(path: str | os.PathLike[str] | None = None) -> SuffixTable:
    """从 JSON 载入后缀表；path 为空时依次取环境变量、内置文件。"""
    raw_path = path or os.environ.get(SUFFIX_CONFIG_ENV) or DEFAULT_SUFFIX_FILE
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    payload = json.loads(candidate.read_text(encoding="utf-8"))
    suffixes = tuple(
        dict.fromkeys(item.strip() for item in payload.get("suffixes", ()) if item.strip())
    )
    if not suffixes:
        raise ValueError("后缀表为空，请检查配置文件：" + str(candidate))
    return SuffixTable(version=str(payload.get("version", "unknown")), suffixes=suffixes)


@lru_cache(maxsize=8)
def cached_suffix_table(path: str | None = None) -> SuffixTable:
    """进程内缓存的后缀表，避免每次归一化都读盘。"""
    return load_suffix_table(path)
