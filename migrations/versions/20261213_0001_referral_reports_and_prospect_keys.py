"""建立 referral_reports 与 prospect_keys 两张表及部分唯一索引

Revision ID: 20261213_0001
Revises:
Create Date: 2026-12-13

枚举取值在此处以字面量重复一次（迁移必须自成一体，不能随模型演进改变历史含义）；
tests/test_migration.py 会比对迁移产物与模型 metadata，发现漂移即失败。
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from referral_normalize.ddl import drop_guard_statements, guard_statements

revision = "20261213_0001"
down_revision = None
branch_labels = None
depends_on = None

REPORTER_TYPES = ("channel", "referrer")
INTENDED_PRODUCTS = ("membership", "office", "event_partner", "other")
REPORT_STATUSES = (
    "submitted",
    "accepted",
    "rejected_duplicate",
    "rejected_existing_customer",
    "rejected_invalid",
    "withdrawn",
    "expired",
    "converted",
)
REJECT_REASON_CODES = (
    "duplicate_protection",
    "existing_customer",
    "invalid_identity",
    "invalid_contact",
    "outside_scope",
    "insufficient_evidence",
    "other",
)
KEY_TYPES = ("uscc", "name", "phone")


def _in_clause(column: str, allowed: tuple[str, ...]) -> str:
    return column + " IN (" + ", ".join("'" + item + "'" for item in allowed) + ")"


def upgrade() -> None:
    op.create_table(
        "referral_reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("org_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reporter_type", sa.String(length=16), nullable=False),
        sa.Column("reporter_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("prospect_company_name", sa.String(length=200), nullable=False),
        sa.Column("prospect_uscc", sa.String(length=18), nullable=True),
        sa.Column("prospect_contact_name", sa.String(length=100), nullable=False),
        sa.Column("prospect_contact_phone_enc", sa.String(length=512), nullable=False),
        sa.Column("prospect_phone_hash", sa.String(length=80), nullable=False),
        sa.Column("intended_product", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.String(length=500), nullable=False, server_default=""),
        # 报备时间由应用侧服务端时钟写入，不设数据库默认值，避免绕过 UTC 与不可改守卫。
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="submitted",
        ),
        sa.Column("reject_reason_code", sa.String(length=48), nullable=True),
        sa.Column("protection_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "protection_extended",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("rule_version", sa.String(length=64), nullable=True),
        sa.Column("crm_lead_id", sa.String(length=64), nullable=True),
        sa.CheckConstraint(
            _in_clause("reporter_type", REPORTER_TYPES),
            name="ck_referral_reports_reporter_type",
        ),
        sa.CheckConstraint(
            _in_clause("intended_product", INTENDED_PRODUCTS),
            name="ck_referral_reports_intended_product",
        ),
        sa.CheckConstraint(
            _in_clause("status", REPORT_STATUSES),
            name="ck_referral_reports_status",
        ),
        sa.CheckConstraint(
            "(reject_reason_code IS NULL) OR "
            + _in_clause("reject_reason_code", REJECT_REASON_CODES),
            name="ck_referral_reports_reject_reason_code",
        ),
        sa.CheckConstraint(
            "(status NOT LIKE 'rejected%') OR (reject_reason_code IS NOT NULL)",
            name="ck_referral_reports_rejected_needs_reason",
        ),
        sa.CheckConstraint(
            "length(notes) <= 500",
            name="ck_referral_reports_notes_length",
        ),
    )
    op.create_index("ix_referral_reports_org_id", "referral_reports", ["org_id"])
    op.create_index(
        "ix_referral_reports_org_status", "referral_reports", ["org_id", "status"]
    )
    op.create_index(
        "ix_referral_reports_org_protection_until",
        "referral_reports",
        ["org_id", "protection_until"],
    )
    op.create_index(
        "ix_referral_reports_reported_at",
        "referral_reports",
        ["org_id", "reported_at"],
    )

    op.create_table(
        "prospect_keys",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("org_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("key_type", sa.String(length=16), nullable=False),
        sa.Column("key_value", sa.String(length=256), nullable=False),
        sa.Column(
            "report_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("referral_reports.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.CheckConstraint(
            _in_clause("key_type", KEY_TYPES),
            name="ck_prospect_keys_key_type",
        ),
    )
    op.create_index("ix_prospect_keys_org_id", "prospect_keys", ["org_id"])
    op.create_index("ix_prospect_keys_report_id", "prospect_keys", ["report_id"])
    op.create_index(
        "ix_prospect_keys_org_type", "prospect_keys", ["org_id", "key_type"]
    )
    op.create_index(
        "uq_prospect_keys_active_org_type_value",
        "prospect_keys",
        ["org_id", "key_type", "key_value"],
        unique=True,
        postgresql_where=sa.text("is_active"),
        sqlite_where=sa.text("is_active"),
    )

    dialect = op.get_bind().dialect.name
    for statement in guard_statements(dialect):
        op.execute(statement)


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    for statement in drop_guard_statements(dialect):
        op.execute(statement)
    op.drop_index("uq_prospect_keys_active_org_type_value", table_name="prospect_keys")
    op.drop_index("ix_prospect_keys_org_type", table_name="prospect_keys")
    op.drop_index("ix_prospect_keys_report_id", table_name="prospect_keys")
    op.drop_index("ix_prospect_keys_org_id", table_name="prospect_keys")
    op.drop_table("prospect_keys")
    op.drop_index("ix_referral_reports_reported_at", table_name="referral_reports")
    op.drop_index(
        "ix_referral_reports_org_protection_until", table_name="referral_reports"
    )
    op.drop_index("ix_referral_reports_org_status", table_name="referral_reports")
    op.drop_index("ix_referral_reports_org_id", table_name="referral_reports")
    op.drop_table("referral_reports")
