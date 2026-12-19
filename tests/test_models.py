"""两张表的约束与防护：部分唯一索引、Check 约束、不可变字段、软删除。"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError

from referral_normalize.db import utcnow
from referral_normalize.errors import (
    ImmutableFieldError,
    InvalidStatusTransitionError,
    RuleVersionLockedError,
)
from referral_normalize.models import ProspectKey, ReferralReport

from . import support

BASE_REPORT = {
    "org_id": support.ORG_ID,
    "reporter_type": "channel",
    "reporter_id": support.REPORTER_ID,
    "prospect_company_name": "云杉科技",
    "prospect_contact_name": "林小满",
    "prospect_contact_phone_enc": "enc-token",
    "prospect_phone_hash": "hmac-sha256-v1:" + "0" * 64,
    "intended_product": "membership",
}


def _report(**overrides) -> ReferralReport:
    data = dict(BASE_REPORT)
    data["reported_at"] = utcnow()
    data.update(overrides)
    return ReferralReport(**data)


def test_partial_unique_index_is_declared(engine):
    with engine.connect() as connection:
        if engine.dialect.name == "postgresql":
            sql = connection.execute(
                text(
                    "SELECT indexdef FROM pg_indexes WHERE schemaname = current_schema() "
                    "AND indexname = 'uq_prospect_keys_active_org_type_value'"
                )
            ).scalar_one_or_none()
        else:
            sql = connection.execute(
                text(
                    "SELECT sql FROM sqlite_master WHERE type = 'index' "
                    "AND name = 'uq_prospect_keys_active_org_type_value'"
                )
            ).scalar_one_or_none()
    assert sql is not None, "部分唯一索引不存在"
    sql = sql.lower()
    assert "unique" in sql
    assert "where is_active" in sql


def test_immutability_triggers_are_installed(engine):
    with engine.connect() as connection:
        if engine.dialect.name == "postgresql":
            names = set(
                connection.execute(
                    text(
                        "SELECT tgname FROM pg_trigger WHERE NOT tgisinternal "
                        "AND tgrelid = 'referral_reports'::regclass"
                    )
                ).scalars()
            )
            functions = set(
                connection.execute(
                    text(
                        "SELECT p.proname FROM pg_trigger t JOIN pg_proc p "
                        "ON p.oid = t.tgfoid WHERE NOT t.tgisinternal "
                        "AND t.tgrelid = 'referral_reports'::regclass"
                    )
                ).scalars()
            )
            assert functions == {"referral_reports_immutable_guard"}
            assert names == {"trg_referral_reports_immutable"}
            return
        names = {
            row[0]
            for row in connection.execute(
                text("SELECT name FROM sqlite_master WHERE type = 'trigger'")
            )
        }
    assert "trg_referral_reports_reported_at_immutable" in names
    assert "trg_referral_reports_rule_version_locked" in names


def test_duplicate_active_key_is_rejected(session, service):
    report = support.submit(service)
    session.add_all(service.build_keys(report))
    session.flush()
    session.add(
        ProspectKey(
            org_id=report.org_id,
            report_id=report.id,
            key_type="name",
            key_value=report.prospect_company_name,
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_inactive_key_releases_the_slot(session, service):
    report = support.submit(service)
    service.accept(report)
    service.deactivate_keys(report)
    session.flush()
    session.add(
        ProspectKey(
            org_id=report.org_id,
            report_id=report.id,
            key_type="name",
            key_value=report.prospect_company_name,
        )
    )
    session.flush()
    active = session.execute(
        text(
            "SELECT count(*) FROM prospect_keys WHERE key_value = :value AND is_active"
        ),
        {"value": report.prospect_company_name},
    ).scalar_one()
    assert active == 1


def test_same_key_in_another_org_is_allowed(session, service):
    first = support.submit(service)
    session.add_all(service.build_keys(first))
    session.flush()
    other_org = uuid.UUID("37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0010")
    session.add(
        ProspectKey(
            org_id=other_org,
            report_id=first.id,
            key_type="name",
            key_value=first.prospect_company_name,
        )
    )
    session.flush()
    assert True


def test_reported_at_cannot_be_changed_by_orm(session, service):
    report = support.submit(service)
    session.flush()
    report.reported_at = datetime(2027, 1, 1, tzinfo=timezone.utc)
    with pytest.raises(ImmutableFieldError) as excinfo:
        session.flush()
    assert excinfo.value.code == "immutable_field"


def test_reported_at_cannot_be_changed_by_sql(session, engine, service):
    report = support.submit(service)
    session.commit()
    report_id = report.id.hex if engine.dialect.name == "sqlite" else str(report.id)
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(
                text("UPDATE referral_reports SET reported_at = :ts WHERE id = :id"),
                {"ts": "2027-01-01 00:00:00.000000", "id": report_id},
            )


def test_rule_version_is_locked_after_accept(session, service):
    report = support.submit(service)
    service.accept(report)
    report.rule_version = "rules-2027.01"
    with pytest.raises(RuleVersionLockedError) as excinfo:
        session.flush()
    assert excinfo.value.code == "rule_version_locked"


def test_rule_version_cannot_be_changed_by_sql_after_accept(session, engine, service):
    report = support.submit(service)
    service.accept(report)
    session.commit()
    report_id = report.id.hex if engine.dialect.name == "sqlite" else str(report.id)
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(
                text("UPDATE referral_reports SET rule_version = :v WHERE id = :id"),
                {"v": "rules-2027.01", "id": report_id},
            )


def test_illegal_status_transition_is_blocked(session, service):
    report = support.submit(service)
    report.status = "converted"
    with pytest.raises(InvalidStatusTransitionError) as excinfo:
        session.flush()
    assert excinfo.value.code == "invalid_status_transition"


def test_notes_length_is_enforced(session):
    session.add(_report(notes="字" * 501))
    # PostgreSQL 的 VARCHAR(500) 在 CHECK 之前先拒绝超长值（DataError），SQLite 走到 CHECK。
    with pytest.raises((IntegrityError, DataError)):
        session.flush()
    session.rollback()


def test_status_value_is_enforced(session):
    session.add(_report(status="unknown_status"))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_rejected_status_requires_reason(session):
    session.add(_report(status="rejected_invalid"))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_key_type_value_is_enforced(session, service):
    report = support.submit(service)
    session.add(
        ProspectKey(
            org_id=report.org_id,
            report_id=report.id,
            key_type="email",
            key_value="any",
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_soft_delete_only_marks_timestamp(session, service):
    report = support.submit(service)
    assert report.is_deleted is False
    report.soft_delete()
    assert report.is_deleted is True
    assert report.deleted_at is not None
    assert report.deleted_at.tzinfo is not None


def test_business_columns_are_present(session):
    columns = {column.name for column in ReferralReport.__table__.columns}
    for name in ("id", "org_id", "site_id", "created_at", "created_by", "updated_at", "deleted_at"):
        assert name in columns
    expected = {
        "reporter_type",
        "reporter_id",
        "prospect_company_name",
        "prospect_uscc",
        "prospect_contact_name",
        "prospect_contact_phone_enc",
        "prospect_phone_hash",
        "intended_product",
        "notes",
        "reported_at",
        "status",
        "reject_reason_code",
        "protection_until",
        "protection_extended",
        "rule_version",
        "crm_lead_id",
    }
    assert expected.issubset(columns)
    key_columns = {column.name for column in ProspectKey.__table__.columns}
    assert {"key_type", "key_value", "report_id", "is_active"}.issubset(key_columns)
