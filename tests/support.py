"""测试共用常量与构造器（全部为编造的标识与数据）。"""

from __future__ import annotations

import uuid

from referral_normalize.service import SubmitPayload

ORG_ID = uuid.UUID("37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0001")
SITE_ID = uuid.UUID("37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0002")
REPORTER_ID = uuid.UUID("37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0003")
OPERATOR_ID = uuid.UUID("37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0004")

USCC_SAMPLE = "91999999MA0000001N"
PHONE_SAMPLE = "+86 199 0000 0001"
COMPANY_SAMPLE = "杭州 云杉 科技有限公司"


def payload(**overrides) -> SubmitPayload:
    """构造一个合法的提交入参，可按需覆盖单字段。"""
    data = {
        "reporter_type": "channel",
        "reporter_id": REPORTER_ID,
        "prospect_company_name": COMPANY_SAMPLE,
        "prospect_contact_name": "林小满",
        "prospect_contact_phone": PHONE_SAMPLE,
        "intended_product": "membership",
        "notes": "虚构样例，仅用于本地测试",
        "prospect_uscc": USCC_SAMPLE,
    }
    data.update(overrides)
    return SubmitPayload(**data)


def submit(service, **overrides):
    """通过服务提交一单，默认挂在 ORG_ID / SITE_ID 下。"""
    return service.submit(ORG_ID, payload(**overrides), site_id=SITE_ID)
