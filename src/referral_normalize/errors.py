"""归一化与状态机异常：全部带机器可读 code，便于日志与断言。"""

from __future__ import annotations


class ReferralError(ValueError):
    """本模块异常的根类型。"""

    code = "referral_error"

    def __init__(self, message: str, *, detail: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail or ""

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message, "detail": self.detail}


class NormalizationError(ReferralError):
    code = "normalization_error"


class EmptyCompanyNameError(NormalizationError):
    code = "empty_company_name"


class InvalidUSCCError(NormalizationError):
    code = "invalid_uscc"


class InvalidPhoneError(NormalizationError):
    code = "invalid_phone"


class FieldValidationError(ReferralError):
    code = "field_validation"


class MissingSecretError(ReferralError):
    code = "missing_secret"


class DuplicateProspectKeyError(ReferralError):
    code = "duplicate_prospect_key"


class InvalidStatusTransitionError(ReferralError):
    code = "invalid_status_transition"


class ImmutableFieldError(ReferralError):
    code = "immutable_field"


class RuleVersionLockedError(ReferralError):
    code = "rule_version_locked"


class CipherError(ReferralError):
    code = "cipher_error"
