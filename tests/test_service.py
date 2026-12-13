"""受理流程：提交归一化、受理建标识、驳回释放、转化与保护期。"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from referral_normalize.errors import (
    FieldValidationError,
    InvalidStatusTransitionError,
)
from referral_normalize.models import ProspectKey
from referral_normalize.stubs import create_crm_lead, resolve_reporter

from . import support


def test_submit_normalizes_and_pseudonymizes(session, service, cipher, clock):
    report = support.submit(service)
    assert report.status == "submitted"
    assert report.prospect_company_name == "杭州云杉科技"
    assert report.prospect_uscc == support.USCC_SAMPLE
    assert report.prospect_phone_hash.startswith("hmac-sha256-v1:")
    assert cipher.decrypt(report.prospect_contact_phone_enc) == "19900000001"
    assert report.reported_at == clock()
    assert report.protection_until is None
    assert report.rule_version is None
    assert report.prospect_keys == []


def test_submit_keeps_plaintext_phone_out_of_every_column(session, service):
    report = support.submit(service)
    row = session.execute(
        select(report.__class__).where(report.__class__.id == report.id)
    ).scalar_one()
    for column in ("prospect_contact_phone_enc", "prospect_phone_hash"):
        assert "19900000001" not in getattr(row, column)


def test_submit_rejects_over_long_notes(service):
    with pytest.raises(FieldValidationError) as excinfo:
        support.submit(service, notes="字" * 501)
    assert excinfo.value.code == "field_validation"


def test_submit_rejects_blank_contact_name(service):
    with pytest.raises(FieldValidationError):
        support.submit(service, prospect_contact_name="   ")


def test_accept_locks_rule_version_and_sets_protection(session, service):
    report = support.submit(service)
    service.accept(report)
    assert report.status == "accepted"
    assert report.rule_version == "rules-2026.12"
    assert report.protection_until == report.reported_at + timedelta(days=90)
    assert report.protection_extended is False
    keys = session.execute(
        select(ProspectKey).where(ProspectKey.report_id == report.id)
    ).scalars().all()
    assert {key.key_type for key in keys} == {"name", "uscc", "phone"}
    assert all(key.is_active for key in keys)


def test_accept_creates_only_two_keys_without_uscc(session, service):
    report = support.submit(service, prospect_uscc=None)
    service.accept(report)
    keys = session.execute(
        select(ProspectKey).where(ProspectKey.report_id == report.id)
    ).scalars().all()
    assert {key.key_type for key in keys} == {"name", "phone"}


def test_accept_rejects_duplicate_active_prospect(session, service):
    first = support.submit(service)
    service.accept(first)
    session.commit()
    second = support.submit(service)
    with pytest.raises(IntegrityError):
        service.accept(second)
    session.rollback()


def test_reject_sets_reason_and_deactivates_keys(session, service):
    report = support.submit(service)
    service.accept(report)
    service.reject(report, "rejected_duplicate", "duplicate_protection")
    assert report.status == "rejected_duplicate"
    assert report.reject_reason_code == "duplicate_protection"
    remaining = session.execute(
        select(ProspectKey).where(
            ProspectKey.report_id == report.id,
            ProspectKey.is_active.is_(True),
        )
    ).scalars().all()
    assert remaining == []


def test_reject_requires_rejected_status(service):
    report = support.submit(service)
    with pytest.raises(FieldValidationError):
        service.reject(report, "withdrawn", "other")


def test_convert_keeps_keys_active_and_sets_crm_lead(session, service):
    report = support.submit(service)
    service.accept(report)
    service.convert(report, "stub-crm-abc123def456")
    assert report.status == "converted"
    assert report.crm_lead_id == "stub-crm-abc123def456"
    active = session.execute(
        select(ProspectKey).where(
            ProspectKey.report_id == report.id,
            ProspectKey.is_active.is_(True),
        )
    ).scalars().all()
    assert len(active) == 3


def test_convert_requires_accepted_status(service):
    report = support.submit(service)
    with pytest.raises(InvalidStatusTransitionError):
        service.convert(report, "stub-crm-abc123def456")


def test_convert_requires_lead_id(service):
    report = support.submit(service)
    service.accept(report)
    with pytest.raises(FieldValidationError):
        service.convert(report, "   ")


def test_withdraw_from_submitted(service):
    report = support.submit(service)
    service.withdraw(report)
    assert report.status == "withdrawn"


def test_expire_from_accepted(service):
    report = support.submit(service)
    service.accept(report)
    service.expire(report)
    assert report.status == "expired"


def test_terminal_status_cannot_move_again(service):
    report = support.submit(service)
    service.withdraw(report)
    with pytest.raises(InvalidStatusTransitionError):
        service.accept(report)


def test_extend_protection_adds_configured_days(service):
    report = support.submit(service)
    service.accept(report)
    original = report.protection_until
    service.extend_protection(report)
    assert report.protection_until == original + timedelta(days=30)
    assert report.protection_extended is True


def test_extend_protection_requires_accepted(service):
    report = support.submit(service)
    with pytest.raises(InvalidStatusTransitionError):
        service.extend_protection(report)


def test_crm_stub_returns_stable_lead_id(service):
    report = support.submit(service)
    first = create_crm_lead(report)
    second = create_crm_lead(report)
    assert first.crm_lead_id == second.crm_lead_id
    assert first.accepted is True
    assert first.crm_lead_id.startswith("stub-crm-")


def test_reporter_stub_is_deterministic():
    assert resolve_reporter("channel", "C-001") == resolve_reporter("channel", "C-001")
    assert resolve_reporter("channel", "C-001") != resolve_reporter("channel", "C-002")
