"""企业名归一化：统一全半角与括号、去空白，再按可配置后缀表剥离后缀。"""

from __future__ import annotations

import re
import unicodedata

from .errors import EmptyCompanyNameError
from .suffixes import SuffixTable, cached_suffix_table

BRACKET_TRANSLATION = str.maketrans(
    {
        "【": "(" ,
        "】": ")",
        "〔": "(",
        "〕": ")",
        "〖": "(",
        "〗": ")",
        "[": "(",
        "]": ")",
        "{": "(",
        "}": ")",
        "《": "(",
        "》": ")",
    }
)
TRIM_CHARS = "·-—_ "
WHITESPACE = re.compile(r"\s+")
MAX_STRIP_ROUNDS = 4


def _strip_suffixes(text: str, suffixes: tuple[str, ...], max_rounds: int) -> tuple[str, list[str]]:
    """按长度倒序多轮剥离后缀，直到无可剥离或达到轮次上限。"""
    stripped: list[str] = []
    for _ in range(max_rounds):
        for suffix in suffixes:
            if text.endswith(suffix):
                text = text[: -len(suffix)].strip(TRIM_CHARS)
                stripped.append(suffix)
                break
        else:
            break
        if not text:
            break
    return text, stripped


def normalize_company_name(
    raw: str | None,
    *,
    table: SuffixTable | None = None,
    max_strip_rounds: int = MAX_STRIP_ROUNDS,
) -> str:
    """返回用于查重与标识的企业名主干串。

    步骤：NFKC 全半角统一 → 括号统一为半角圆括号 → 去掉全部空白 → 拉丁字母转大写
    → 去首尾连接符 → 按后缀表倒序多轮剥离 → 空串报错。
    """
    if raw is None:
        raise EmptyCompanyNameError("企业名为空")
    text = unicodedata.normalize("NFKC", raw)
    text = text.translate(BRACKET_TRANSLATION)
    text = WHITESPACE.sub("", text)
    text = text.upper().strip(TRIM_CHARS)
    if not text:
        raise EmptyCompanyNameError("企业名去掉空白后为空", detail=raw)
    ordinal = table or cached_suffix_table()
    text, stripped = _strip_suffixes(text, ordinal.ordered(), max_strip_rounds)
    if not text:
        raise EmptyCompanyNameError("企业名剥离后缀后为空", detail=";".join(stripped))
    return text
