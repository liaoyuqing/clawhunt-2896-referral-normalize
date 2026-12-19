"""报备单不可变字段的数据库级防护：迁移与测试共用同一份 DDL。"""

from __future__ import annotations

POSTGRES_FUNCTION = """
CREATE OR REPLACE FUNCTION referral_reports_immutable_guard()
RETURNS trigger AS $$
BEGIN
  IF NEW.reported_at IS DISTINCT FROM OLD.reported_at THEN
    RAISE EXCEPTION 
      'referral_reports.reported_at is immutable after insert'
      USING ERRCODE = '23514';
  END IF;
  IF NEW.rule_version IS DISTINCT FROM OLD.rule_version
     AND OLD.status <> 'submitted' THEN
    RAISE EXCEPTION 
      'referral_reports.rule_version is locked once accepted'
      USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

POSTGRES_TRIGGER = """
CREATE TRIGGER trg_referral_reports_immutable
BEFORE UPDATE ON referral_reports
FOR EACH ROW EXECUTE FUNCTION referral_reports_immutable_guard();
"""

SQLITE_REPORTED_AT = """
CREATE TRIGGER IF NOT EXISTS trg_referral_reports_reported_at_immutable
BEFORE UPDATE OF reported_at ON referral_reports
FOR EACH ROW
WHEN NEW.reported_at IS NOT OLD.reported_at
BEGIN
  SELECT RAISE(ABORT, 'reported_at is immutable after insert');
END;
"""

SQLITE_RULE_VERSION = """
CREATE TRIGGER IF NOT EXISTS trg_referral_reports_rule_version_locked
BEFORE UPDATE OF rule_version ON referral_reports
FOR EACH ROW
WHEN NEW.rule_version IS NOT OLD.rule_version AND OLD.status <> 'submitted'
BEGIN
  SELECT RAISE(ABORT, 'rule_version is locked once accepted');
END;
"""

POSTGRES_DROP_TRIGGER = (
    "DROP TRIGGER IF EXISTS trg_referral_reports_immutable ON referral_reports;"
)
POSTGRES_DROP_FUNCTION = "DROP FUNCTION IF EXISTS referral_reports_immutable_guard();"
SQLITE_DROP_TRIGGERS = (
    "DROP TRIGGER IF EXISTS trg_referral_reports_reported_at_immutable;",
    "DROP TRIGGER IF EXISTS trg_referral_reports_rule_version_locked;",
)


def guard_statements(dialect: str) -> tuple[str, ...]:
    """返回该方言下安装不可变字段防护的语句序列。"""
    if dialect == "postgresql":
        return (POSTGRES_FUNCTION, POSTGRES_TRIGGER)
    if dialect == "sqlite":
        return (SQLITE_REPORTED_AT, SQLITE_RULE_VERSION)
    return ()


def drop_guard_statements(dialect: str) -> tuple[str, ...]:
    """返回卸载防护的语句序列（降级与测试清理用）。"""
    if dialect == "postgresql":
        # PostgreSQL 的触发器依赖触发器函数：先摘触发器再删函数，否则降级会被依赖拦住。
        return (POSTGRES_DROP_TRIGGER, POSTGRES_DROP_FUNCTION)
    if dialect == "sqlite":
        return SQLITE_DROP_TRIGGERS
    return ()
