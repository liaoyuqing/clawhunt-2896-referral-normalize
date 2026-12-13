"""手机号归一化与 HMAC 哈希：向量、错误码、密钥来源与不可逆性。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from referral_normalize.errors import InvalidPhoneError, MissingSecretError
from referral_normalize.phone import (
    HASH_SCHEME,
    hash_phone,
    normalize_phone,
    normalize_phone_hash,
)

DATA = json.loads(
    (Path(__file__).parent / "data" / "phone_vectors.json").read_text(encoding="utf-8")
)
VALID = DATA["valid"]
INVALID = DATA["invalid"]
KEY = "unit-test-phone-hmac-key-2026"


@pytest.mark.parametrize("vector", VALID, ids=[vector["normalized"] for vector in VALID])
def test_phone_normalization_vectors(vector):
    assert normalize_phone(vector["raw"]) == vector["normalized"], vector["note"]


@pytest.mark.parametrize("vector", INVALID, ids=[vector["note"] for vector in INVALID])
def test_invalid_phone_is_rejected(vector):
    with pytest.raises(InvalidPhoneError) as excinfo:
        normalize_phone(vector["raw"])
    assert excinfo.value.code == "invalid_phone"


def test_phone_none_is_rejected():
    with pytest.raises(InvalidPhoneError):
        normalize_phone(None)


def test_hash_is_stable_and_scheme_prefixed():
    first = hash_phone("19900000001", key=KEY)
    second = hash_phone("19900000001", key=KEY)
    assert first == second
    assert first.startswith(HASH_SCHEME + ":")
    assert len(first.split(":")[1]) == 64


def test_hash_of_formatted_and_plain_input_match():
    formatted = normalize_phone_hash("+86 199-0000-0001", key=KEY)
    plain = normalize_phone_hash("19900000001", key=KEY)
    assert formatted == plain


def test_hash_differs_with_different_keys():
    assert hash_phone("19900000001", key=KEY) != hash_phone("19900000001", key=KEY + "-rotated")


def test_hash_rejects_unnormalized_input():
    with pytest.raises(InvalidPhoneError):
        hash_phone("+86 199 0000 0001", key=KEY)


def test_missing_key_raises_missing_secret(monkeypatch):
    monkeypatch.delenv("REFERRAL_PHONE_HMAC_KEY", raising=False)
    with pytest.raises(MissingSecretError) as excinfo:
        hash_phone("19900000001")
    assert excinfo.value.code == "missing_secret"


def test_short_key_is_rejected():
    with pytest.raises(MissingSecretError):
        hash_phone("19900000001", key="short-key")


def test_key_can_come_from_environment(monkeypatch):
    monkeypatch.setenv("REFERRAL_PHONE_HMAC_KEY", KEY)
    assert hash_phone("19900000001") == hash_phone("19900000001", key=KEY)
