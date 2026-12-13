"""迁移产物与模型 metadata 的逐项一致性：列、可空性、默认值、索引、约束。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect

from referral_normalize import models  # noqa: F401  注册 metadata
from referral_normalize.db import Base
from referral_normalize.enums import (
    IntendedProduct,
    ProspectKeyType,
    RejectReasonCode,
    ReportStatus,
    ReporterType,
    values,
)

ROOT = Path(__file__).resolve().parents[1]
PARTIAL_INDEX = "uq_prospect_keys_active_org_type_value"


def _alembic(args: list[str], db_path: Path) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["DATABASE_URL"] = "sqlite:///" + db_path.as_posix()
    env["PYTHONIOENCODING"] = "utf-8"
    completed = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert completed.returncode == 0, completed.stderr
    return completed


@pytest.fixture()
def migrated(tmp_path):
    db_path = tmp_path / "referral.db"
    _alembic(["upgrade", "head"], db_path)
    engine = create_engine("sqlite:///" + db_path.as_posix(), future=True)
    yield engine
    engine.dispose()


def _create_all_sql() -> str:
    from sqlalchemy.schema import CreateTable

    engine = create_engine("sqlite://")
    try:
        return "\n\n".join(
            str(CreateTable(table).compile(dialect=engine.dialect))
            for table in Base.metadata.sorted_tables
        )
    finally:
        engine.dispose()


def test_column_names_and_nullability_match_models(migrated):
    inspector = inspect(migrated)
    assert set(inspector.get_table_names()) == {
        table.name for table in Base.metadata.sorted_tables
    } | {"alembic_version"}
    for table in Base.metadata.sorted_tables:
        actual = {
            column["name"]: bool(column["nullable"])
            for column in inspector.get_columns(table.name)
        }
        expected = {column.name: bool(column.nullable) for column in table.columns}
        assert actual == expected, table.name


def test_server_side_defaults_match_models(migrated):
    """迁移里没有默认值的列，模型也必须交给应用层写，避免两套入口行为不一致。"""
    inspector = inspect(migrated)
    for table in Base.metadata.sorted_tables:
        actual = {
            column["name"]: column["default"]
            for column in inspector.get_columns(table.name)
        }
        for column in table.columns:
            if column.server_default is None:
                assert actual[column.name] is None, (table.name, column.name)


def test_indexes_match_models(migrated):
    inspector = inspect(migrated)
    for table in Base.metadata.sorted_tables:
        actual = {index["name"] for index in inspector.get_indexes(table.name)}
        expected = {index.name for index in table.indexes}
        assert actual == expected, table.name


def test_create_all_and_migration_agree_on_constraints():
    """create_all（测试入口）与迁移（生产入口）必须产出同一批 CHECK 约束。"""
    sql = _create_all_sql()
    for table in Base.metadata.sorted_tables:
        for constraint in table.constraints:
            name = getattr(constraint, "name", None)
            if name and name.startswith("ck_"):
                assert name in sql, name
    for name in (
        "ck_referral_reports_reporter_type",
        "ck_referral_reports_intended_product",
        "ck_referral_reports_status",
        "ck_referral_reports_reject_reason_code",
        "ck_referral_reports_rejected_needs_reason",
        "ck_referral_reports_notes_length",
        "ck_prospect_keys_key_type",
    ):
        assert name in sql


def test_partial_unique_index_keeps_where_clause(migrated):
    with migrated.connect() as connection:
        sql = connection.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE name = '" + PARTIAL_INDEX + "'"
        ).scalar_one()
    assert "UNIQUE INDEX" in sql.upper()
    assert "WHERE is_active" in sql


def test_partial_unique_index_only_covers_active_rows(migrated):
    with migrated.begin() as connection:
        org = "37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0001"
        report = "37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0101"
        other = "37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0102"
        connection.exec_driver_sql(
            "INSERT INTO referral_reports (id, org_id, reporter_type, reporter_id, "
            "prospect_company_name, prospect_contact_name, prospect_contact_phone_enc, "
            "prospect_phone_hash, intended_product, created_at, updated_at, reported_at) "
            "VALUES (?, ?, 'channel', ?, '杭州云杉科技', '联系人甲', 'enc', 'hash', "
            "'membership', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (report, org, "37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0003"),
        )
        connection.exec_driver_sql(
            "INSERT INTO referral_reports (id, org_id, reporter_type, reporter_id, "
            "prospect_company_name, prospect_contact_name, prospect_contact_phone_enc, "
            "prospect_phone_hash, intended_product, created_at, updated_at, reported_at) "
            "VALUES (?, ?, 'channel', ?, '宁波青禾科技', '联系人乙', 'enc', 'hash', "
            "'office', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (other, org, "37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0003"),
        )
        connection.exec_driver_sql(
            "INSERT INTO prospect_keys (id, org_id, key_type, key_value, report_id, "
            "is_active, created_at, updated_at) VALUES "
            "('37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0201', ?, 'name', '杭州云杉科技', ?, 1, "
            "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (org, report),
        )
        # 同 org 的两个失效行可以并存
        for key_id in ("...0202", "...0203"):
            connection.exec_driver_sql(
                "INSERT INTO prospect_keys (id, org_id, key_type, key_value, report_id, "
                "is_active, created_at, updated_at) VALUES (?, ?, 'name', "
                "'杭州云杉科技', ?, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
                ("37b1a1f4-0d1e-4b46-9a77-6c2f0c1d" + key_id[-4:], org, other),
            )
    with pytest.raises(Exception) as excinfo:
        with migrated.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO prospect_keys (id, org_id, key_type, key_value, report_id, "
                "is_active, created_at, updated_at) VALUES "
                "('37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0204', ?, 'name', "
                "'杭州云杉科技', ?, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
                (org, other),
            )
    assert "UNIQUE" in str(excinfo.value).upper()


def test_migration_declares_every_enum_literal(migrated):
    with migrated.connect() as connection:
        report_sql = connection.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE name = 'referral_reports'"
        ).scalar_one()
        key_sql = connection.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE name = 'prospect_keys'"
        ).scalar_one()
    for enum_class in (ReporterType, IntendedProduct, ReportStatus, RejectReasonCode):
        for item in values(enum_class):
            assert "'" + item + "'" in report_sql
    for item in values(ProspectKeyType):
        assert "'" + item + "'" in key_sql


def test_migration_creates_guard_triggers(migrated):
    with migrated.connect() as connection:
        names = {
            row[0]
            for row in connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type = 'trigger'"
            )
        }
    assert names == {
        "trg_referral_reports_reported_at_immutable",
        "trg_referral_reports_rule_version_locked",
    }


def test_migration_guards_reported_at_immutable(migrated):
    with migrated.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO referral_reports (id, org_id, reporter_type, reporter_id, "
            "prospect_company_name, prospect_contact_name, prospect_contact_phone_enc, "
            "prospect_phone_hash, intended_product, created_at, updated_at, reported_at) "
            "VALUES ('37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0301', "
            "'37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0001', 'channel', "
            "'37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0003', '杭州云杉科技', '联系人甲', "
            "'enc', 'hash', 'membership', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, "
            "CURRENT_TIMESTAMP)"
        )
    with pytest.raises(Exception) as excinfo:
        with migrated.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE referral_reports SET reported_at = '2026-12-14 02:00:00' "
                "WHERE id = '37b1a1f4-0d1e-4b46-9a77-6c2f0c1d0301'"
            )
    assert "reported_at" in str(excinfo.value)


def test_downgrade_removes_both_tables(tmp_path):
    db_path = tmp_path / "referral.db"
    _alembic(["upgrade", "head"], db_path)
    _alembic(["downgrade", "base"], db_path)
    engine = create_engine("sqlite:///" + db_path.as_posix(), future=True)
    try:
        names = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()
    assert "referral_reports" not in names
    assert "prospect_keys" not in names
    assert names <= {"alembic_version"}