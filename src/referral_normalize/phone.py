"""手机号归一化与 HMAC-SHA256 哈希：明文号码不落库。"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import unicodedata

from .errors import InvalidPhoneError, MissingSecretError

HMAC_ENV = "REFERRAL_PHONE_HMAC_KEY"
HASH_SCHEME = "hmac-sha256-v1"
HASH_CONTEXT = b"referral.prospect.phone.v1:"
MIN_KEY_BYTES = 16
DIGITS = re.compile(r"\D")
MOBILE = re.compile(r"^1[3-9]\d{9}$")


def normalize_phone(raw: str | None) -> str:
    """去掉 +86 / 0086 与全部分隔符，返回 11 位大陆手机号。"""
    if raw is None:
        raise InvalidPhoneError("手机号为空")
    text = unicodedata.normalize("NFKC", raw)
    text = DIGITS.sub("", text)
    if not text:
        raise InvalidPhoneError("手机号不含数字", detail=raw)
    if text.startswith("0086") and len(text) == 15:
        text = text[4:]
    elif text.startswith("86") and len(text) == 13:
        text = text[2:]
    if not MOBILE.match(text):
        raise InvalidPhoneError("手机号格式不合法（期望 11 位大陆手机号）", detail=text)
    return text


def _key_bytes(key: str | bytes | None) -> bytes:
    candidate = key if key is not None else os.environ.get(HMAC_ENV)
    if not candidate:
        raise MissingSecretError("缺少手机号哈希密钥", detail="环境变量 " + HMAC_ENV)
    data = candidate.encode("utf-8") if isinstance(candidate, str) else candidate
    if len(data) < MIN_KEY_BYTES:
        raise MissingSecretError("手机号哈希密钥过短", detail="至少 " + str(MIN_KEY_BYTES) + " 字节")
    return data


def hash_phone(normalized: str, *, key: str | bytes | None = None) -> str:
    """对已归一化的手机号计算 HMAC-SHA256，输出带方案前缀的哈希串。"""
    if not MOBILE.match(normalized or ""):
        raise InvalidPhoneError("哈希前必须先归一化手机号", detail=normalized or "")
    digest = hmac.new(
        _key_bytes(key), HASH_CONTEXT + normalized.encode("ascii"), hashlib.sha256
    ).hexdigest()
    return HASH_SCHEME + ":" + digest


def normalize_phone_hash(raw: str | None, *, key: str | bytes | None = None) -> str:
    """一体化入口：去 +86 与分隔符后计算哈希。"""
    return hash_phone(normalize_phone(raw), key=key)
