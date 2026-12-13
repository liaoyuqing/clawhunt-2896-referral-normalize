"""命令行入口：人工复核与证据脚本用，输出 JSON 便于比对。"""

from __future__ import annotations

import argparse
import json
import os
import sys

from .company_name import normalize_company_name
from .errors import MissingSecretError, ReferralError
from .phone import HMAC_ENV, normalize_phone, normalize_phone_hash
from .uscc import check_char, normalize_uscc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="referral-normalize", description="客户标识归一化命令行"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    name = sub.add_parser("name", help="企业名归一化")
    name.add_argument("value")
    uscc = sub.add_parser("uscc", help="统一社会信用代码归一化与校验")
    uscc.add_argument("value")
    uscc.add_argument("--lenient", action="store_true", help="跳过首位登记管理部门校验")
    phone = sub.add_parser("phone", help="手机号归一化；--hash 同时输出哈希")
    phone.add_argument("value")
    phone.add_argument("--hash", action="store_true")
    phone.add_argument(
        "--key",
        default=os.environ.get("HMAC_KEY"),
        help="HMAC 密钥；缺省时读 HMAC_KEY 环境变量",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "name":
            payload = {"normalized": normalize_company_name(args.value)}
        elif args.command == "uscc":
            normalized = normalize_uscc(args.value, strict=not args.lenient)
            payload = {"normalized": normalized, "check_char": check_char((normalized or "")[:17])}
        elif args.command == "phone":
            normalized = normalize_phone(args.value)
            payload = {"normalized": normalized}
            if args.hash:
                if not args.key:
                    raise MissingSecretError(
                        "输出哈希必须提供 --key 或 HMAC_KEY 环境变量",
                        detail=HMAC_ENV,
                    )
                payload["hash"] = normalize_phone_hash(args.value, key=args.key)
        else:
            raise SystemExit(2)
    except ReferralError as exc:
        print(json.dumps(exc.as_dict(), ensure_ascii=False))
        return 2
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
