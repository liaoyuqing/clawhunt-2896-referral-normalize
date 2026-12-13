"""referral_reports（报备单）与 prospect_keys（客户标识）两张业务表。"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Uuid,
    event,
    false,
    func,
    inspect as sa_inspect,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from .db import Base, BusinessColumns, UTCDateTime
from .enums import (
    IntendedProduct,
    ProspectKeyType,
    RejectReasonCode,
    ReportStatus,
    ReporterType,
    can_transition,
    values,
)
from .errors import ImmutableFieldError, InvalidStatusTransitionError, RuleVersionLockedError

NOTES_MAX_LENGTH = 500
COMPANY_NAME_MAX_LENGTH = 200
USCC_LENGTH = 18
PHONE_ENC_MAX_LENGTH = 512
PHONE_HASH_MAX_LENGTH = 80
RULE_VERSION_MAX_LENGTH = 64
CRM_LEAD_ID_MAX_LENGTH = 64
KEY_VALUE_MAX_LENGTH = 256


def in_clause(column: str, enum_class: type) -> str:
    """把枚举值渲染成 IN (...) 片段，供 CHECK 约束复用。"""
    return column + " IN (" + ", ".join("'" + item + "'" for item in values(enum_class)) + ")"


def _validate_notes(target, value, oldvalue, initiator):
    """notes 长度上限在 Python 侧先拦一次，数据库 CHECK 兜底。"""
    if value is None:
        raise ValueError("notes 不能为 None，未填写请传空串")
    if len(value) > NOTES_MAX_LENGTH:
        raise ValueError("notes 超过 " + str(NOTES_MAX_LENGTH) + " 字")
    return value


class ReferralReport(BusinessColumns, Base):
    """转介绍/渠道报备单。

    reported_at 为服务端写入时间，ORM 守卫与数据库触发器双重禁止修改；
    rule_version 只在 submitted 阶段可写，受理后锁定；site_id 允许为空
    （渠道报备不一定绑定站点），created_by 记录发起人。
    """

    __tablename__ = "referral_reports"
    __table_args__ = (
        CheckConstraint(
            in_clause("reporter_type", ReporterType),
            name="ck_referral_reports_reporter_type",
        ),
        CheckConstraint(
            in_clause("intended_product", IntendedProduct),
            name="ck_referral_reports_intended_product",
        ),
        CheckConstraint(
            in_clause("status", ReportStatus),
            name="ck_referral_reports_status",
        ),
        CheckConstraint(
            "(reject_reason_code IS NULL) OR "
            + in_clause("reject_reason_code", RejectReasonCode),
            name="ck_referral_reports_reject_reason_code",
        ),
        CheckConstraint(
            "(status NOT LIKE 'rejected%') OR (reject_reason_code IS NOT NULL)",
            name="ck_referral_reports_rejected_needs_reason",
        ),
        CheckConstraint(
            "length(notes) <= " + str(NOTES_MAX_LENGTH),
            name="ck_referral_reports_notes_length",
        ),
        Index("ix_referral_reports_org_status", "org_id", "status"),
        Index(
            "ix_referral_reports_org_protection_until", "org_id", "protection_until"
        ),
        Index("ix_referral_reports_reported_at", "org_id", "reported_at"),
    )

    reporter_type: Mapped[str] = mapped_column(String(16), nullable=False)
    reporter_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    prospect_company_name: Mapped[str] = mapped_column(
        String(COMPANY_NAME_MAX_LENGTH), nullable=False
    )
    prospect_uscc: Mapped[str | None] = mapped_column(String(USCC_LENGTH), nullable=True)
    prospect_contact_name: Mapped[str] = mapped_column(String(100), nullable=False)
    prospect_contact_phone_enc: Mapped[str] = mapped_column(
        String(PHONE_ENC_MAX_LENGTH), nullable=False
    )
    prospect_phone_hash: Mapped[str] = mapped_column(
        String(PHONE_HASH_MAX_LENGTH), nullable=False
    )
    intended_product: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str] = mapped_column(
        String(NOTES_MAX_LENGTH), nullable=False, default="", server_default=""
    )
    reported_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, server_default=func.now()
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ReportStatus.SUBMITTED.value,
        server_default=ReportStatus.SUBMITTED.value,
    )
    reject_reason_code: Mapped[str | None] = mapped_column(String(48), nullable=True)
    protection_until: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    protection_extended: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    rule_version: Mapped[str | None] = mapped_column(
        String(RULE_VERSION_MAX_LENGTH), nullable=True
    )
    crm_lead_id: Mapped[str | None] = mapped_column(
        String(CRM_LEAD_ID_MAX_LENGTH), nullable=True
    )

    prospect_keys: Mapped[list["ProspectKey"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class ProspectKey(BusinessColumns, Base):
    """客户标识：一行一个归一化键，(org_id, key_type, key_value) 在 is_active 时唯一。"""

    __tablename__ = "prospect_keys"
    __table_args__ = (
        CheckConstraint(
            in_clause("key_type", ProspectKeyType),
            name="ck_prospect_keys_key_type",
        ),
        Index(
            "uq_prospect_keys_active_org_type_value",
            "org_id",
            "key_type",
            "key_value",
            unique=True,
            postgresql_where=text("is_active"),
            sqlite_where=text("is_active"),
        ),
        Index("ix_prospect_keys_report_id", "report_id"),
        Index("ix_prospect_keys_org_type", "org_id", "key_type"),
    )

    key_type: Mapped[str] = mapped_column(String(16), nullable=False)
    key_value: Mapped[str] = mapped_column(String(KEY_VALUE_MAX_LENGTH), nullable=False)
    report_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("referral_reports.id", ondelete="CASCADE"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    report: Mapped[ReferralReport] = relationship(back_populates="prospect_keys")


def _persisted_status(state, target: ReferralReport) -> str | None:
    """取数据库中的原状态：优先用 history，其次用未修改的当前值。"""
    history = state.attrs.status.history
    if history.deleted:
        return history.deleted[0]
    if history.unchanged:
        return history.unchanged[0]
    return None


def guard_report_update(mapper, connection, target: ReferralReport) -> None:
    """ORM 层守卫：reported_at 不可改、rule_version 受理后锁定、状态流转受控。"""
    state = sa_inspect(target)
    if state.attrs.reported_at.history.has_changes():
        raise ImmutableFieldError(
            "reported_at 写入后不可修改", detail="referral_reports.reported_at"
        )
    previous = _persisted_status(state, target)
    if state.attrs.rule_version.history.has_changes():
        if previous is not None and previous != ReportStatus.SUBMITTED.value:
            raise RuleVersionLockedError(
                "rule_version 在受理后锁定", detail="原状态 " + previous
            )
    if state.attrs.status.history.has_changes():
        if previous is not None and not can_transition(previous, target.status):
            raise InvalidStatusTransitionError(
                "非法的状态流转", detail=previous + " -> " + target.status
            )


event.listen(ReferralReport, "before_update", guard_report_update)
validates("notes")(_validate_notes)
