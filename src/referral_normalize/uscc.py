"""统一社会信用代码归一化与 GB 32100-2015 校验位检查。"""

from __future__ import annotations

import re
import unicodedata

from .errors import InvalidUSCCError

CHARSET = "0123456789ABCDEFGHJKLMNPQRTUWXY"
WEIGHTS = (1, 3, 9, 27, 19, 26, 16, 17, 20, 29, 25, 13, 8, 24, 10, 30, 28)
REGISTRATION_AUTHORITIES = frozenset("123456789ANY")
SEPARATORS = re.compile(r"[\s\-_]")
USCC_LENGTH = 18


def check_char(prefix: str) -> str:
    """按 GB 32100-2015 计算 17 位前缀的校验字符。"""
    if len(prefix) != 17:
        raise InvalidUSCCError("校验位输入长度错误", detail=str(len(prefix)))
    total = 0
    for char, weight in zip(prefix, WEIGHTS):
        index = CHARSET.find(char)
        if index < 0:
            raise InvalidUSCCError("校验位输入含非法字符", detail=char)
        total += index * weight
    remainder = 31 - total % 31
    if remainder == 31:
        remainder = 0
    return CHARSET[remainder]


def normalize_uscc(raw: str | None, *, strict: bool = True) -> str | None:
    """转大写、去分隔符并校验长度、字符集、校验位。

    None 或空串返回 None（该字段可空）。strict=True 时额外校验首位登记管理部门代码。
    """
    if raw is None:
        return None
    text = unicodedata.normalize("NFKC", raw)
    text = SEPARATORS.sub("", text).upper()
    if not text:
        return None
    if len(text) != USCC_LENGTH:
        raise InvalidUSCCError("统一社会信用代码长度必须为 18 位", detail=text)
    illegal = [char for char in text if char not in CHARSET]
    if illegal:
        raise InvalidUSCCError("统一社会信用代码含非法字符", detail="".join(illegal))
    expected = check_char(text[:17])
    if text[17] != expected:
        raise InvalidUSCCError("校验位不匹配", detail=text[17] + " != " + expected)
    if strict and text[0] not in REGISTRATION_AUTHORITIES:
        raise InvalidUSCCError("首位登记管理部门代码不在允许集合内", detail=text[0])
    return text
