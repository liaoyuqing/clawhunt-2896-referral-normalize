"""外部依赖接口桩：渠道目录与 CRM 商机写入在本单范围内均未接真实系统。"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass

from .models import ReferralReport


@dataclass(frozen=True)
class StubLeadResult:
    """CRM 商机创建的返回值形状（真实系统返回同名字段）。"""

    crm_lead_id: str
    accepted: bool


def create_crm_lead(report: ReferralReport) -> StubLeadResult:
    """CRM 商机接口桩，对接点为「CRM 商机」工单的创建商机接口（见 README 对接点）。"""
    seed = str(report.id) + "|" + report.prospect_company_name
    token = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]
    return StubLeadResult(crm_lead_id="stub-crm-" + token, accepted=True)


def resolve_reporter(reporter_type: str, reporter_code: str) -> uuid.UUID:
    """渠道/转介绍人目录接口桩：按类型与业务编码生成稳定 UUID，便于本地联调。"""
    seed = str(reporter_type) + ":" + str(reporter_code)
    return uuid.uuid5(uuid.NAMESPACE_URL, "referral-reporter/" + seed)
