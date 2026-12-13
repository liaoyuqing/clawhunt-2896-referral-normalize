"""本地演示：迁移建库 → 提交报备 → 受理建标识 → 驳回释放 → 转化写商机号。

只使用 SQLite 临时库与虚构数据；密钥通过环境变量传入，不写死在文件里。
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from referral_normalize.config import ReferralSettings  # noqa: E402
from referral_normalize.crypto import cipher_from_env  # noqa: E402
from referral_normalize.db import create_schema, session_factory, utcnow  # noqa: E402
from referral_normalize.enums import IntendedProduct, ReporterType  # noqa: E402
from referral_normalize.errors import ReferralError  # noqa: E402
from referral_normalize.service import ReferralService, SubmitPayload  # noqa: E402
from referral_normalize.stubs import resolve_reporter  # noqa: E402

ORG = "37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0001"


def payload(phone: str, company: str) -> SubmitPayload:
    return SubmitPayload(
        reporter_type=ReporterType.CHANNEL.value,
        reporter_id=resolve_reporter("channel", "C-001"),
        prospect_company_name=company,
        prospect_uscc="91999999MA0000001N",
        prospect_contact_name="虚构联系人甲",
        prospect_contact_phone=phone,
        intended_product=IntendedProduct.MEMBERSHIP.value,
        notes="演示用虚构报备",
    )


def submit(service: ReferralService, phone: str, company: str):
    return service.submit(uuid.UUID(ORG), payload(phone, company))


def main() -> int:
    engine = create_engine("sqlite://", future=True)
    create_schema(engine)
    session = session_factory(engine)()
    settings = ReferralSettings.from_env()
    service = ReferralService(session, settings, cipher=cipher_from_env(), clock=utcnow)
    print("rule_version=" + settings.rule_version)
    print("protection_days=" + str(settings.protection_days))

    first = submit(service, "+86 199 0000 0001", "杭州 云杉 科技有限公司")
    print("submit: status=" + first.status + " company=" + first.prospect_company_name)
    print("submit: phone_hash=" + first.prospect_phone_hash[:24] + "...")
    service.accept(first)
    print("accept: status=" + first.status + " rule_version=" + str(first.rule_version))
    print("accept: protection_until=" + first.protection_until.isoformat())
    print("accept: keys=" + ",".join(sorted(key.key_type for key in first.prospect_keys)))

    dupe = submit(service, "199 0000 0001", "杭州云杉科技")
    try:
        service.accept(dupe)
        print("duplicate: accepted (unexpected)")
    except Exception as exc:
        session.rollback()
        print("duplicate: blocked by " + type(exc).__name__)

    service.extend_protection(first)
    print("extend: extended=" + str(first.protection_extended))
    service.convert(first, "stub-crm-demo0001")
    print("convert: status=" + first.status + " crm_lead_id=" + str(first.crm_lead_id))

    second = submit(service, "199 0000 0002", "宁波青禾科技有限公司")
    service.accept(second)
    service.reject(second, "rejected_duplicate", "duplicate_protection")
    print("reject: status=" + second.status + " reason=" + str(second.reject_reason_code))
    print("reject: active_keys=" + str(sum(1 for key in second.prospect_keys if key.is_active)))

    try:
        service.accept(second)
    except ReferralError as exc:
        print("terminal: " + exc.code)
    session.close()
    engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
