"""导出可核对的证据：50 条企业名单测 CSV、16 条号码向量 CSV、约束清单 Markdown。

所有取值都来自 tests/data 下的虚构向量与本仓库的模型定义，不访问外部网络。
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from sqlalchemy.schema import CreateTable
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from referral_normalize import models  # noqa: E402,F401  注册 metadata
from referral_normalize.company_name import normalize_company_name  # noqa: E402
from referral_normalize.db import Base  # noqa: E402
from referral_normalize.errors import ReferralError  # noqa: E402
from referral_normalize.phone import normalize_phone  # noqa: E402

DATA = ROOT / "tests" / "data"


def export_company_names(target: Path) -> tuple[int, int]:
    cases = json.loads((DATA / "company_names.json").read_text(encoding="utf-8"))["cases"]
    passed = 0
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case_id", "raw", "normalized", "expected", "result", "note"])
        for case in cases:
            try:
                actual = normalize_company_name(case["raw"])
            except ReferralError as exc:
                actual = "<" + exc.code + ">"
            ok = actual == case["expected"]
            passed += int(ok)
            writer.writerow(
                [case["id"], case["raw"], actual, case["expected"], "PASS" if ok else "FAIL", case["note"]]
            )
    return passed, len(cases)


def export_phone_vectors(target: Path) -> tuple[int, int]:
    data = json.loads((DATA / "phone_vectors.json").read_text(encoding="utf-8"))
    rows = [(item, True) for item in data["valid"]] + [(item, False) for item in data["invalid"]]
    passed = 0
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["raw", "should_accept", "normalized_or_error", "expected", "result"])
        for item, should_accept in rows:
            raw = item["raw"]
            expected = item.get("normalized", "") if should_accept else "<invalid_phone>"
            try:
                actual = normalize_phone(raw)
            except ReferralError as exc:
                actual = "<" + exc.code + ">"
            ok = actual == expected
            passed += int(ok)
            writer.writerow(
                [raw, "yes" if should_accept else "no", actual, expected, "PASS" if ok else "FAIL"]
            )
    return passed, len(rows)


def _constraint_sort_key(table, constraint) -> str:
    return _constraint_name(table, constraint)


def _constraint_name(table, constraint) -> str:
    """主键与外键在模型侧没有显式命名，这里按落库后的实际名称补上。"""
    if constraint.name:
        return str(constraint.name)
    if constraint.__class__.__name__ == "PrimaryKeyConstraint":
        return table.name + "_pkey"
    if constraint.__class__.__name__ == "ForeignKeyConstraint":
        return table.name + "_" + "_".join(column.name for column in constraint.columns) + "_fkey"
    return constraint.__class__.__name__


def export_constraints(target: Path) -> int:
    engine = create_engine("sqlite://")
    lines = [
        "# 约束与索引清单（由模型 metadata 自动导出）",
        "",
        "下表由 scripts/export_evidence.py 读取 SQLAlchemy 模型生成，与迁移产物在",
        "tests/test_migration.py 中逐项比对。",
        "",
    ]
    try:
        for table in Base.metadata.sorted_tables:
            lines.append("## " + table.name)
            lines.append("")
            lines.append("| 列 | 类型 | 可空 | 默认值 |")
            lines.append("| --- | --- | --- | --- |")
            for column in table.columns:
                default = "-" if column.server_default is None else str(column.server_default.arg)
                lines.append(
                    "| " + column.name + " | " + str(column.type) + " | "
                    + ("是" if column.nullable else "否") + " | " + default + " |"
                )
            lines.append("")
            lines.append("| 类型 | 名称 | 定义 |")
            lines.append("| --- | --- | --- |")
            for constraint in sorted(
                table.constraints, key=lambda item: _constraint_sort_key(table, item)
            ):
                name = _constraint_name(table, constraint)
                text = str(constraint.sqltext) if hasattr(constraint, "sqltext") else name
                lines.append("| 约束 | " + name + " | `" + str(text) + "` |")
            for index in sorted(table.indexes, key=lambda item: item.name):
                where = getattr(index.dialect_options["sqlite"], "where", None)
                definition = ", ".join(column.name for column in index.columns)
                if where is not None:
                    definition += " WHERE " + str(where)
                lines.append(
                    "| 索引 | " + str(index.name) + " | `" + definition + "` 唯一="
                    + ("是" if index.unique else "否") + " |"
                )
            lines.append("")
            lines.append("```sql")
            lines.append(str(CreateTable(table).compile(dialect=engine.dialect)).strip())
            lines.append("```")
            lines.append("")
    finally:
        engine.dispose()
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return sum(len(table.constraints) + len(table.indexes) for table in Base.metadata.sorted_tables)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="导出证据文件")
    parser.add_argument("--out", default=str(ROOT / "docs" / "checks"))
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    company_pass, company_total = export_company_names(out / "company-names.csv")
    phone_pass, phone_total = export_phone_vectors(out / "phone-vectors.csv")
    constraint_count = export_constraints(out / "constraint-matrix.md")
    print("company_names: " + str(company_pass) + "/" + str(company_total) + " PASS")
    print("phone_vectors: " + str(phone_pass) + "/" + str(phone_total) + " PASS")
    print("constraints_and_indexes: " + str(constraint_count) + " items")
    return 0 if company_pass == company_total and phone_pass == phone_total else 1


if __name__ == "__main__":
    sys.exit(main())
