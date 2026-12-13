"""报备受理流程：提交、受理、驳回、撤回、过期、转化与保护期延长。"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import update
from sqlalchemy.orm import Session

from .company_name import normalize_company_name
from .config import ReferralSettings
from .crypto import EnvelopeCipher, cipher_from_env
from .db import utcnow
from .enums import (
    REJECTED_STATUSES,
    ProspectKeyType,
    ReportStatus,
    RejectReasonCode,
)
from .errors import FieldValidationError, InvalidStatusTransitionError
from .models import NOTES_MAX_LENGTH, ProspectKey, ReferralReport
from .phone import hash_phone, normalize_phone
from .uscc import normalize_uscc

Clock = Callable[[], datetime]


def _value(item) -> str:
    """枚举或字符串统一取字符串值。"""
    return str(getattr(item, "value", item))


@dataclass(frozen=True)
class SubmitPayload:
    """提交报备时的入参（明文手机号只在此处短暂存在）。"""

    reporter_type: str
    reporter_id: uuid.UUID
    prospect_company_name: str
    prospect_contact_name: str
    prospect_contact_phone: str
    intended_product: str
    notes: str = ""
    prospect_uscc: str | None = None


class ReferralService:
    """把归一化、哈希、保护期与标识写入收敛到一个服务对象，便于工单间复用。"""

    def __init__(
        self,
        session: Session,
        settings: ReferralSettings,
        *,
        cipher: EnvelopeCipher | None = None,
        clock: Clock = utcnow,
    ) -> None:
        self._session = session
        self._settings = settings
        self._cipher = cipher or cipher_from_env()
        self._clock = clock

    # ------------------------------------------------------------------ 提交
    def submit(
        self,
        org_id: uuid.UUID,
        payload: SubmitPayload,
        *,
        site_id: uuid.UUID | None = None,
        created_by: uuid.UUID | None = None,
    ) -> ReferralReport:
        """归一化 + 加密 + 哈希后落库，状态置 submitted。"""
        notes = payload.notes or ""
        if len(notes) > NOTES_MAX_LENGTH:
            raise FieldValidationError(
                "备注超过长度上限", detail=str(len(notes)) + " > " + str(NOTES_MAX_LENGTH)
            )
        if not (payload.prospect_contact_name or "").strip():
            raise FieldValidationError("联系人姓名不能为空")
        normalized_name = normalize_company_name(
            payload.prospect_company_name, table=self._settings.suffix_table
        )
        uscc = normalize_uscc(payload.prospect_uscc)
        phone = normalize_phone(payload.prospect_contact_phone)
        report = ReferralReport(
            org_id=org_id,
            site_id=site_id,
            created_by=created_by,
            reporter_type=_value(payload.reporter_type),
            reporter_id=payload.reporter_id,
            prospect_company_name=normalized_name,
            prospect_uscc=uscc,
            prospect_contact_name=payload.prospect_contact_name.strip(),
            prospect_contact_phone_enc=self._cipher.encrypt(phone),
            prospect_phone_hash=hash_phone(phone, key=self._settings.phone_hmac_key),
            intended_product=_value(payload.intended_product),
            notes=notes,
            reported_at=self._clock(),
            status=ReportStatus.SUBMITTED.value,
        )
        self._session.add(report)
        self._session.flush()
        return report

    # ------------------------------------------------------------------ 标识
    def build_keys(self, report: ReferralReport) -> list[ProspectKey]:
        """按报备单生成三类标识行（企业名、统一社会信用代码、手机号哈希）。"""
        if report.id is None:
            raise FieldValidationError("生成标识前必须先落库取得 report.id")
        common = {
            "org_id": report.org_id,
            "site_id": report.site_id,
            "report_id": report.id,
            "created_by": report.created_by,
        }
        rows = [
            ProspectKey(
                key_type=ProspectKeyType.NAME.value,
                key_value=report.prospect_company_name,
                **common,
            )
        ]
        if report.prospect_uscc:
            rows.append(
                ProspectKey(
                    key_type=ProspectKeyType.USCC.value,
                    key_value=report.prospect_uscc,
                    **common,
                )
            )
        if report.prospect_phone_hash:
            rows.append(
                ProspectKey(
                    key_type=ProspectKeyType.PHONE.value,
                    key_value=report.prospect_phone_hash,
                    **common,
                )
            )
        return rows

    def deactivate_keys(self, report: ReferralReport) -> int:
        """把该报备单的标识置为失效，释放 (org, type, value) 上的唯一约束占用。"""
        result = self._session.execute(
            update(ProspectKey)
            .where(
                ProspectKey.report_id == report.id,
                ProspectKey.is_active.is_(True),
            )
            .values(is_active=False)
            .execution_options(synchronize_session="fetch")
        )
        return int(result.rowcount or 0)

    # ------------------------------------------------------------------ 状态
    def accept(
        self,
        report: ReferralReport,
        *,
        rule_version: str | None = None,
        protection_days: int | None = None,
    ) -> ReferralReport:
        """受理：锁定规则版本、写保护期、生成客户标识。

        标识冲突（同一 org 下已存在同类型同值的 active 键）会在此 flush 抛出
        IntegrityError，调用方应整单回滚，并按 rejected_duplicate 处理。
        """
        self._require_status(report, {ReportStatus.SUBMITTED.value})
        report.status = ReportStatus.ACCEPTED.value
        report.rule_version = rule_version or self._settings.rule_version
        days = protection_days or self._settings.protection_days
        base = report.reported_at or self._clock()
        report.protection_until = base + timedelta(days=days)
        self._session.add_all(self.build_keys(report))
        self._session.flush()
        return report

    def reject(
        self,
        report: ReferralReport,
        status: str,
        reason_code: str | RejectReasonCode,
    ) -> ReferralReport:
        """驳回：写入原因码并释放已占用的标识名额。

        提交后与受理后都可能驳回：受理后复核出重复或存量客户时，需要撤回保护期
        并让同名、同信用代码、同号码的标识重新可被占用。
        """
        target = _value(status)
        if target not in REJECTED_STATUSES:
            raise FieldValidationError("驳回状态必须属于 rejected_*", detail=target)
        self._require_status(
            report, {ReportStatus.SUBMITTED.value, ReportStatus.ACCEPTED.value}
        )
        report.status = target
        report.reject_reason_code = _value(reason_code)
        self.deactivate_keys(report)
        self._session.flush()
        return report

    def withdraw(self, report: ReferralReport) -> ReferralReport:
        self._require_status(
            report, {ReportStatus.SUBMITTED.value, ReportStatus.ACCEPTED.value}
        )
        report.status = ReportStatus.WITHDRAWN.value
        self.deactivate_keys(report)
        self._session.flush()
        return report

    def expire(self, report: ReferralReport) -> ReferralReport:
        self._require_status(
            report, {ReportStatus.SUBMITTED.value, ReportStatus.ACCEPTED.value}
        )
        report.status = ReportStatus.EXPIRED.value
        self.deactivate_keys(report)
        self._session.flush()
        return report

    def convert(self, report: ReferralReport, crm_lead_id: str) -> ReferralReport:
        """转化：写入 CRM 商机号；标识保持 active，用于拦截重复报备。"""
        self._require_status(report, {ReportStatus.ACCEPTED.value})
        if not (crm_lead_id or "").strip():
            raise FieldValidationError("转化必须提供 CRM 商机号")
        report.status = ReportStatus.CONVERTED.value
        report.crm_lead_id = crm_lead_id.strip()
        self._session.flush()
        return report

    def extend_protection(
        self, report: ReferralReport, *, days: int | None = None
    ) -> ReferralReport:
        """延长保护期并置 protection_extended=True。"""
        self._require_status(report, {ReportStatus.ACCEPTED.value})
        span = days or self._settings.protection_extension_days
        base = report.protection_until or (report.reported_at or self._clock())
        report.protection_until = base + timedelta(days=span)
        report.protection_extended = True
        self._session.flush()
        return report

    # ------------------------------------------------------------------ 断言
    @staticmethod
    def _require_status(report: ReferralReport, allowed: set[str]) -> None:
        if report.status not in allowed:
            raise InvalidStatusTransitionError(
                "当前状态不允许该操作",
                detail=report.status + " not in " + ",".join(sorted(allowed)),
            )
