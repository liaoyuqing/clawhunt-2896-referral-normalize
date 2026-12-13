"""领域枚举：以字符串常量落库，便于迁移演进与跨库兼容。"""

from __future__ import annotations

from enum import StrEnum


class ReporterType(StrEnum):
    """报备人类型：渠道（channel）或转介绍人（referrer）。"""

    CHANNEL = "channel"
    REFERRER = "referrer"


class IntendedProduct(StrEnum):
    """意向产品。"""

    MEMBERSHIP = "membership"
    OFFICE = "office"
    EVENT_PARTNER = "event_partner"
    OTHER = "other"


class ReportStatus(StrEnum):
    """报备单状态。"""

    SUBMITTED = "submitted"
    ACCEPTED = "accepted"
    REJECTED_DUPLICATE = "rejected_duplicate"
    REJECTED_EXISTING_CUSTOMER = "rejected_existing_customer"
    REJECTED_INVALID = "rejected_invalid"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"
    CONVERTED = "converted"


class RejectReasonCode(StrEnum):
    """驳回原因码，与状态组合使用。"""

    DUPLICATE_PROTECTION = "duplicate_protection"
    EXISTING_CUSTOMER = "existing_customer"
    INVALID_IDENTITY = "invalid_identity"
    INVALID_CONTACT = "invalid_contact"
    OUTSIDE_SCOPE = "outside_scope"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    OTHER = "other"


class ProspectKeyType(StrEnum):
    """客户标识类型：统一社会信用代码、企业名、手机号哈希。"""

    USCC = "uscc"
    NAME = "name"
    PHONE = "phone"


REJECTED_STATUSES: tuple[str, ...] = (
    ReportStatus.REJECTED_DUPLICATE.value,
    ReportStatus.REJECTED_EXISTING_CUSTOMER.value,
    ReportStatus.REJECTED_INVALID.value,
)

TERMINAL_STATUSES: tuple[str, ...] = (
    ReportStatus.WITHDRAWN.value,
    ReportStatus.EXPIRED.value,
    ReportStatus.CONVERTED.value,
)

STATUS_TRANSITIONS: dict[str, frozenset[str]] = {
    ReportStatus.SUBMITTED.value: frozenset(
        {
            ReportStatus.ACCEPTED.value,
            ReportStatus.WITHDRAWN.value,
            ReportStatus.EXPIRED.value,
            *REJECTED_STATUSES,
        }
    ),
    ReportStatus.ACCEPTED.value: frozenset(
        {
            ReportStatus.CONVERTED.value,
            ReportStatus.WITHDRAWN.value,
            ReportStatus.EXPIRED.value,
            # 受理后复核发现重复或存量客户时，允许回退驳回并释放标识。
            *REJECTED_STATUSES,
        }
    ),
    **{status: frozenset() for status in (*REJECTED_STATUSES, *TERMINAL_STATUSES)},
}


def values(enum_class: type[StrEnum]) -> tuple[str, ...]:
    """返回枚举全部字符串值，供建表约束与测试复用。"""
    return tuple(member.value for member in enum_class)


def can_transition(current: str, target: str) -> bool:
    """判断状态流转是否在允许集合内。"""
    return target in STATUS_TRANSITIONS.get(current, frozenset())
