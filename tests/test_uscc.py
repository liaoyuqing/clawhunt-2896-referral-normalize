"""统一社会信用代码：向量、校验位、字符集、严格模式与空值。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from referral_normalize.errors import InvalidUSCCError
from referral_normalize.uscc import CHARSET, WEIGHTS, check_char, normalize_uscc

DATA = json.loads(
    (Path(__file__).parent / "data" / "uscc_vectors.json").read_text(encoding="utf-8")
)
VECTORS = DATA["valid"]


def _independent_check(prefix: str) -> str:
    """独立写法的校验位实现：用取模归零表达，验证结果与主实现一致。"""
    total = sum(CHARSET.index(char) * WEIGHTS[index] for index, char in enumerate(prefix))
    return CHARSET[(31 - total % 31) % 31]


@pytest.mark.parametrize("vector", VECTORS, ids=[vector["canonical"] for vector in VECTORS])
def test_uscc_vectors(vector):
    assert normalize_uscc(vector["raw"]) == vector["canonical"], vector["note"]


@pytest.mark.parametrize("vector", VECTORS, ids=[vector["canonical"] for vector in VECTORS])
def test_check_char_matches_independent_implementation(vector):
    prefix = vector["canonical"][:17]
    assert check_char(prefix) == _independent_check(prefix)


def test_uscc_none_and_blank_return_none():
    assert normalize_uscc(None) is None
    assert normalize_uscc("") is None
    assert normalize_uscc("   ") is None


def test_uscc_wrong_check_digit_is_rejected():
    broken = VECTORS[0]["canonical"][:17] + ("X" if VECTORS[0]["canonical"][17] != "X" else "Y")
    with pytest.raises(InvalidUSCCError) as excinfo:
        normalize_uscc(broken)
    assert excinfo.value.code == "invalid_uscc"
    assert "校验位" in excinfo.value.message


def test_uscc_length_is_validated():
    with pytest.raises(InvalidUSCCError) as excinfo:
        normalize_uscc("91999999MA0000001")
    assert excinfo.value.code == "invalid_uscc"


@pytest.mark.parametrize("char", ["I", "O", "S", "V", "Z"])
def test_uscc_charset_excludes_confusing_letters(char):
    candidate = VECTORS[0]["canonical"][:10] + char + VECTORS[0]["canonical"][11:]
    with pytest.raises(InvalidUSCCError):
        normalize_uscc(candidate)


def test_strict_mode_checks_registration_authority():
    prefix = "01999999MA0000001"
    candidate = prefix + check_char(prefix)
    with pytest.raises(InvalidUSCCError) as excinfo:
        normalize_uscc(candidate)
    assert "登记管理部门" in excinfo.value.message
    assert normalize_uscc(candidate, strict=False) == candidate
