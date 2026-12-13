"""报备单数据模型与客户标识归一化（全部为虚构演示数据）。"""

from .company_name import normalize_company_name
from .config import ReferralSettings
from .crypto import EnvelopeCipher, cipher_from_env
from .models import ProspectKey, ReferralReport
from .phone import hash_phone, normalize_phone, normalize_phone_hash
from .service import ReferralService, SubmitPayload
from .suffixes import SuffixTable, load_suffix_table
from .uscc import check_char, normalize_uscc

__all__ = [
    "EnvelopeCipher",
    "ProspectKey",
    "ReferralReport",
    "ReferralService",
    "ReferralSettings",
    "SubmitPayload",
    "SuffixTable",
    "cipher_from_env",
    "hash_phone",
    "load_suffix_table",
    "normalize_company_name",
    "normalize_phone",
    "normalize_phone_hash",
    "normalize_uscc",
    "check_char",
]
