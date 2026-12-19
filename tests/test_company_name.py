"""企业名归一化：50 条虚构企业名向量 + 后缀表可配置 + 幂等与边界。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from referral_normalize.company_name import normalize_company_name
from referral_normalize.errors import EmptyCompanyNameError
from referral_normalize.suffixes import SuffixTable, load_suffix_table

DATA = json.loads(
    (Path(__file__).parent / "data" / "company_names.json").read_text(encoding="utf-8")
)
CASES = DATA["cases"]


def test_vector_file_has_fifty_cases():
    assert len(CASES) == 50
    assert len({case["id"] for case in CASES}) == 50


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_company_name_vectors(case):
    actual = normalize_company_name(case["raw"])
    assert actual == case["expected"], (
        case["id"] + " 期望 " + case["expected"] + " 实际 " + actual + " 说明 " + case["note"]
    )


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_company_name_is_idempotent(case):
    once = normalize_company_name(case["raw"])
    assert normalize_company_name(once) == once


@pytest.mark.parametrize("raw", [None, "", "   ", "　", "有限公司", "集团", "有限责任公司"])
def test_company_name_rejects_empty_or_suffix_only(raw):
    with pytest.raises(EmptyCompanyNameError) as excinfo:
        normalize_company_name(raw)
    assert excinfo.value.code == "empty_company_name"


def test_suffix_table_is_configurable():
    custom = SuffixTable(version="test", suffixes=("株式会社", "研究所"))
    assert normalize_company_name("云杉株式会社", table=custom) == "云杉"
    assert normalize_company_name("云杉株式会社") == "云杉株式会社"


def test_default_suffix_table_covers_required_suffixes():
    table = load_suffix_table()
    for suffix in ("有限公司", "有限责任公司", "股份有限公司", "集团"):
        assert suffix in table.suffixes
    assert table.version


def test_strip_round_limit_is_respected():
    text = "云杉控股集团有限公司"
    assert normalize_company_name(text) == "云杉"
    # 一轮只剥一个后缀，且按长度倒序优先命中更长的「集团有限公司」。
    assert normalize_company_name(text, max_strip_rounds=1) == "云杉控股"
    assert normalize_company_name(text, max_strip_rounds=2) == "云杉"


def test_brackets_are_unified_across_widths():
    variants = [
        "云杉（杭州）有限公司",
        "云杉(杭州)有限公司",
        "云杉【杭州】有限公司",
        "云杉〔杭州〕有限公司",
        "云杉[杭州]有限公司",
    ]
    assert {normalize_company_name(item) for item in variants} == {"云杉(杭州)"}


def test_brackets_example_pair_are_equivalent():
    """AC1 原文括号用例：全角括号与半角括号（末尾带一个空格）归一化结果相同。"""
    fullwidth = "示例科技（甲）有限公司"
    halfwidth_with_trailing_space = "示例科技(甲)有限公司 "
    assert normalize_company_name(fullwidth) == "示例科技(甲)"
    assert normalize_company_name(halfwidth_with_trailing_space) == "示例科技(甲)"
    assert normalize_company_name(fullwidth) == normalize_company_name(
        halfwidth_with_trailing_space
    )
