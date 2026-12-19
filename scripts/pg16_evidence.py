# PostgreSQL 16 真实迁移（07）与 AC3/AC4（08）证据采集。
# 用法：把环境变量 DATABASE_URL 设为专用 PostgreSQL 16 库的连接串后运行本脚本；
# 脚本不回显连接串、主机或凭据，只清理并操作本项目的两张业务表、alembic_version 与 plpgsql 防护函数。

from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / 'docs' / 'logs'
DATABASE_URL = os.environ.get('DATABASE_URL', '').strip()
REVISION = '20261213_0001'
GUARD_FUNCTION = 'referral_reports_immutable_guard'
GUARD_TRIGGER = 'trg_referral_reports_immutable'
PARTIAL_INDEX = 'uq_prospect_keys_active_org_type_value'
TABLES = ['alembic_version', 'prospect_keys', 'referral_reports']

INSERT_REPORT = (
    "INSERT INTO referral_reports (id, org_id, created_at, updated_at, reporter_type, "
    "reporter_id, prospect_company_name, prospect_contact_name, prospect_contact_phone_enc, "
    "prospect_phone_hash, intended_product, reported_at) VALUES (:id, :org, "
    "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 'channel', :reporter, :company, :contact, "
    ":phone_enc, :phone_hash, 'membership', CURRENT_TIMESTAMP)"
)
INSERT_KEY = (
    "INSERT INTO prospect_keys (id, org_id, created_at, updated_at, key_type, key_value, "
    "report_id, is_active) VALUES (:id, :org, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, "
    "'name', :value, :report_id, TRUE)"
)
UPDATE_REPORTED_AT = (
    "UPDATE referral_reports SET reported_at = reported_at + interval '1 day' WHERE id = :id"
)


def sanitize(value: str) -> str:
    out = value
    if DATABASE_URL:
        out = out.replace(DATABASE_URL, '<DATABASE_URL>')
    try:
        url = make_url(DATABASE_URL)
        if url.password and len(str(url.password)) >= 4:
            out = out.replace(str(url.password), '<password>')
        if url.host and len(str(url.host)) >= 4:
            out = out.replace(str(url.host), '<db-host>')
    except Exception:
        pass
    for variant in (str(ROOT), str(ROOT).replace('\\', '/')):
        out = out.replace(variant, '<repo>')
    out = re.sub(r'[A-Za-z]:[\\/][^\\s<>|]+', '<local-path>', out)
    return out


def checked_url() -> None:
    if not DATABASE_URL.startswith('postgresql'):
        raise SystemExit('需要把 DATABASE_URL 设为 PostgreSQL 连接串后再运行。')
    url = make_url(DATABASE_URL)
    if (url.database or '') in ('', 'postgres', 'template0', 'template1') or url.database is None:
        raise SystemExit('拒绝在系统库或未命名库上运行证据脚本。')


def make_engine():
    return create_engine(DATABASE_URL, future=True)


def cleanup(engine) -> None:
    statements = [
        'DROP TABLE IF EXISTS prospect_keys, referral_reports, alembic_version CASCADE',
        'DROP FUNCTION IF EXISTS ' + GUARD_FUNCTION + '() CASCADE',
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.exec_driver_sql(statement)


def run_command(lines, args, display):
    env = dict(os.environ)
    env['DATABASE_URL'] = DATABASE_URL
    env['PYTHONIOENCODING'] = 'utf-8'
    completed = subprocess.run(args, cwd=str(ROOT), env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    output = (completed.stdout + completed.stderr).strip()
    lines.append('')
    lines.append('$ ' + display)
    lines.append('[exit code: ' + str(completed.returncode) + ']')
    lines.append(sanitize(output) if output else '(no output)')
    return completed.returncode, output


def run_alembic(lines, *args):
    rc, _ = run_command(lines, [sys.executable, '-m', 'alembic', *args], 'python -m alembic ' + ' '.join(args))
    return rc


def run_pytest(lines, *args):
    return run_command(lines, [sys.executable, '-m', 'pytest', *args], 'python -m pytest ' + ' '.join(args))


def snapshot(engine) -> dict:
    with engine.connect() as connection:
        database, user, server_version_num = connection.execute(
            text("SELECT current_database(), current_user, current_setting('server_version_num')")
        ).one()
        version = connection.execute(text('SELECT version()')).scalar_one()
        tables = [row[0] for row in connection.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"))]
        functions = [row[0] for row in connection.execute(text('SELECT proname FROM pg_proc WHERE proname = :name'), {'name': GUARD_FUNCTION})]
        triggers = [row[0] + ' -> ' + row[1] for row in connection.execute(text("SELECT t.tgname, p.proname FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid JOIN pg_class c ON c.oid = t.tgrelid WHERE c.relname = 'referral_reports' AND NOT t.tgisinternal ORDER BY t.tgname"))]
        indexes = [row[0] for row in connection.execute(text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND tablename IN ('referral_reports', 'prospect_keys') ORDER BY indexname"))]
        indexdef = None
        if PARTIAL_INDEX in indexes:
            indexdef = connection.execute(text("SELECT indexdef FROM pg_indexes WHERE schemaname = 'public' AND indexname = :name"), {'name': PARTIAL_INDEX}).scalar_one()
        versions = []
        if 'alembic_version' in tables:
            versions = [row[0] for row in connection.execute(text('SELECT version_num FROM alembic_version ORDER BY version_num'))]
    return {'database': database, 'user': user, 'server_version_num': server_version_num, 'version': version, 'tables': tables, 'functions': functions, 'triggers': triggers, 'indexes': indexes, 'indexdef': indexdef, 'versions': versions}


def describe(lines, snap, title):
    lines.append('')
    lines.append('--- ' + title + ' ---')
    lines.append('SELECT version() => ' + snap['version'])
    lines.append('current_database=' + snap['database'] + ' current_user=' + snap['user'] + ' server_version_num=' + snap['server_version_num'])
    lines.append('public tables=' + (', '.join(snap['tables']) or '(none)'))
    lines.append('alembic_version=' + (', '.join(snap['versions']) or '(empty)'))
    lines.append('guard functions=' + (', '.join(snap['functions']) or '(none)'))
    lines.append('referral_reports triggers=' + (', '.join(snap['triggers']) or '(none)'))
    lines.append('project indexes=' + (', '.join(snap['indexes']) or '(none)'))
    if snap['indexdef']:
        lines.append('partial unique index => ' + snap['indexdef'])


def at_head(snap) -> bool:
    return (snap['tables'] == TABLES and snap['versions'] == [REVISION] and snap['functions'] == [GUARD_FUNCTION] and snap['triggers'] == [GUARD_TRIGGER + ' -> ' + GUARD_FUNCTION] and PARTIAL_INDEX in snap['indexes'] and 'WHERE is_active' in (snap['indexdef'] or ''))


def at_base(snap) -> bool:
    return (snap['tables'] == ['alembic_version'] and snap['versions'] == [] and snap['functions'] == [] and snap['triggers'] == [] and snap['indexes'] == [])


def header(title):
    return ['=== ' + title + ' ===', '采集时间(UTC): ' + datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), '连接来源: 进程环境变量 DATABASE_URL（日志不回显连接串、主机、凭据）', '说明: 仅清理并操作本项目两张业务表、alembic_version 与 plpgsql 防护函数。']


def write_log(name, lines):
    LOGS.mkdir(parents=True, exist_ok=True)
    path = LOGS / name
    path.write_text(sanitize('\n'.join(lines).rstrip() + '\n'), encoding='utf-8', newline='\n')
    server_line = next((line for line in lines if line.startswith('SELECT version() => ')), 'unknown')
    print(name + ' written, ' + server_line)


def collect_07():
    lines = header('PostgreSQL 16 真实迁移证据（07-pg16-migrate）')
    failures = []
    engine = make_engine()
    try:
        lines.append('')
        lines.append('--- 清理本项目既有对象 ---')
        lines.append('$ SQL: DROP TABLE IF EXISTS prospect_keys, referral_reports, alembic_version CASCADE; DROP FUNCTION IF EXISTS ' + GUARD_FUNCTION + '() CASCADE;')
        cleanup(engine)
        pre = snapshot(engine)
        describe(lines, pre, '升级前（干净库）')
        if pre['tables'] != [] or pre['functions'] != []:
            failures.append('升级前库不干净')
        if not str(pre['server_version_num']).startswith('16'):
            failures.append('服务端主版本不是 16: ' + pre['server_version_num'])
        if not pre['version'].startswith('PostgreSQL 16.'):
            failures.append('version() 不是 PostgreSQL 16: ' + pre['version'])
        if run_alembic(lines, 'upgrade', 'head') != 0:
            failures.append('第一次 upgrade head 失败')
        up = snapshot(engine)
        describe(lines, up, '第一次 upgrade head 之后')
        if not at_head(up):
            failures.append('第一次 upgrade head 后对象未达预期')
        if run_alembic(lines, 'current') != 0:
            failures.append('alembic current 失败')
        if run_alembic(lines, 'downgrade', 'base') != 0:
            failures.append('downgrade base 失败')
        down = snapshot(engine)
        describe(lines, down, 'downgrade base 之后')
        if not at_base(down):
            failures.append('downgrade base 后仍有残留对象')
        if run_alembic(lines, 'upgrade', 'head') != 0:
            failures.append('第二次 upgrade head 失败')
        up2 = snapshot(engine)
        describe(lines, up2, '第二次 upgrade head 之后')
        if not at_head(up2):
            failures.append('第二次 upgrade head 后对象未恢复')
    finally:
        engine.dispose()
    lines.append('')
    if failures:
        lines.append('结论: 失败 - ' + '; '.join(failures))
    else:
        lines.append('结论: 通过 - upgrade head -> downgrade base -> upgrade head 均 exit 0；降级清空触发器、函数与两张表，再升级后两表、部分唯一索引、触发器与 plpgsql 函数全部恢复。')
    write_log('07-pg16-migrate.log', lines)
    return failures


def attempt(engine, sql, params=None):
    try:
        with engine.begin() as connection:
            result = connection.execute(text(sql), params or {})
            rowcount = result.rowcount
        return {'ok': True, 'rowcount': rowcount}
    except SQLAlchemyError as exc:
        original = exc.orig
        diag = getattr(original, 'diag', None)
        return {'ok': False, 'error': type(exc).__name__, 'orig': type(original).__name__, 'sqlstate': getattr(original, 'sqlstate', None), 'constraint': getattr(diag, 'constraint_name', None), 'message': str(original).strip()}


def show_attempt(lines, title, sql, params, result):
    lines.append('')
    lines.append('$ SQL: ' + ' '.join(sql.split()))
    if params:
        lines.append('  params: ' + ', '.join(key + '=' + str(value) for key, value in params.items()))
    if result['ok']:
        lines.append(title + ': ok (rowcount=' + str(result['rowcount']) + ')')
    else:
        lines.append(title + ': rejected')
        lines.append('  error_type=' + result['error'] + ' orig_type=' + result['orig'] + ' sqlstate=' + str(result['sqlstate']) + ' constraint=' + str(result['constraint']))
        lines.append('  message=' + ' | '.join(line.strip() for line in result['message'].splitlines()))


def collect_08():
    lines = header('PostgreSQL 16 AC3/AC4 真实用例证据（08-pg16-ac34）')
    failures = []
    engine = make_engine()
    try:
        lines.append('')
        lines.append('--- 清理本项目既有对象后升级到 head ---')
        lines.append('$ SQL: DROP TABLE IF EXISTS prospect_keys, referral_reports, alembic_version CASCADE; DROP FUNCTION IF EXISTS ' + GUARD_FUNCTION + '() CASCADE;')
        cleanup(engine)
        if run_alembic(lines, 'upgrade', 'head') != 0:
            failures.append('AC3/4 前 upgrade head 失败')
        snap = snapshot(engine)
        describe(lines, snap, '直接 SQL 复核前（迁移产物）')
        if not at_head(snap):
            failures.append('AC3/4 前迁移产物不在预期 head 状态')
        if not str(snap['server_version_num']).startswith('16'):
            failures.append('服务端主版本不是 16: ' + snap['server_version_num'])
        org = '52d0c6a1-0001-4f3e-9b7a-289600000001'
        reporter = '52d0c6a1-0002-4f3e-9b7a-289600000002'
        report_a = '52d0c6a1-0003-4f3e-9b7a-289600000003'
        report_b = '52d0c6a1-0004-4f3e-9b7a-289600000004'
        report_c = '52d0c6a1-0005-4f3e-9b7a-289600000005'
        key_a = '52d0c6a1-0006-4f3e-9b7a-289600000006'
        key_b = '52d0c6a1-0007-4f3e-9b7a-289600000007'
        lines.append('')
        lines.append('========== AC3：同一 org 同一 key 两条 is_active=true 记录，第二条必须插入失败 ==========')
        for rid, company, contact in ((report_a, '杭州云杉科技', '联系人甲'), (report_b, '杭州云杉科技', '联系人乙'), (report_c, '宁波青禾科技', '联系人丙')):
            params = {'id': rid, 'org': org, 'reporter': reporter, 'company': company, 'contact': contact, 'phone_enc': 'enc-token-demo', 'phone_hash': 'hmac-sha256-v1:' + '0' * 64}
            result = attempt(engine, INSERT_REPORT, params)
            show_attempt(lines, 'INSERT referral_reports ' + rid, INSERT_REPORT, params, result)
            if not result['ok']:
                failures.append('AC3 前置插入报备单失败: ' + rid)
        key_a_params = {'id': key_a, 'org': org, 'value': '杭州云杉科技', 'report_id': report_a}
        result = attempt(engine, INSERT_KEY, key_a_params)
        show_attempt(lines, 'INSERT 第一条 active key ' + key_a, INSERT_KEY, key_a_params, result)
        if not result['ok']:
            failures.append('AC3 第一条 active key 插入失败')
        key_b_params = {'id': key_b, 'org': org, 'value': '杭州云杉科技', 'report_id': report_b}
        result = attempt(engine, INSERT_KEY, key_b_params)
        show_attempt(lines, 'INSERT 第二条 active key ' + key_b + '（应失败）', INSERT_KEY, key_b_params, result)
        if result['ok'] or result['sqlstate'] != '23505' or result['constraint'] != PARTIAL_INDEX:
            failures.append('AC3 第二条 active key 未被部分唯一索引拒绝')
        lines.append('')
        lines.append('========== AC4：UPDATE referral_reports.reported_at 必须被 plpgsql 触发器拒绝 ==========')
        update_params = {'id': report_a}
        result = attempt(engine, UPDATE_REPORTED_AT, update_params)
        show_attempt(lines, 'UPDATE reported_at（应失败）', UPDATE_REPORTED_AT, update_params, result)
        if result['ok'] or result['sqlstate'] != '23514' or 'referral_reports.reported_at is immutable after insert' not in result['message']:
            failures.append('AC4 UPDATE reported_at 未被拒绝')
        lines.append('')
        lines.append('========== pytest：真实 PostgreSQL 下运行迁移用例与 AC3/AC4 两条模型用例 ==========')
        rc, test_output = run_pytest(lines, 'tests/test_migration.py', 'tests/test_models.py::test_duplicate_active_key_is_rejected', 'tests/test_models.py::test_reported_at_cannot_be_changed_by_sql', '-v', '--no-header', '-p', 'no:randomly', '-W', 'ignore')
        if rc != 0 or '12 passed' not in test_output:
            failures.append('pytest PG 迁移与 AC3/AC4 用例未全部通过 rc=' + str(rc))
    finally:
        engine.dispose()
    lines.append('')
    if failures:
        lines.append('结论: 失败 - ' + '; '.join(failures))
    else:
        lines.append('结论: 通过 - 直接 SQL 与 pytest 双重验证：同 org 同 key 第二条 is_active=true 插入被部分唯一索引 ' + PARTIAL_INDEX + ' 拒绝（SQLSTATE 23505）；UPDATE reported_at 被触发器函数 ' + GUARD_FUNCTION + ' 拒绝（SQLSTATE 23514）；PostgreSQL server_version_num=' + snap['server_version_num'] + '。')
    write_log('08-pg16-ac34.log', lines)
    return failures


def main() -> int:
    checked_url()
    failures = collect_07() + collect_08()
    if failures:
        sys.stderr.write(sanitize('pg16_evidence 失败: ' + '; '.join(failures)) + '\n')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
