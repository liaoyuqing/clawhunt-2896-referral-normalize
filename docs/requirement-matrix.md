# 需求要点 × 实现 × 证据 对照表

工单 S6-REF-005 的 acceptance_criteria 为空，验收以「本单范围」逐条为准。下表列出范围要点、
实现位置与可复现证据；证据路径相对仓库根。`docs/logs` 下的 SQLite 与离线证据由 `scripts/run_all_logs.cmd` 一次生成；
PostgreSQL 16 的真实迁移与 AC3/AC4 证据由 `scripts/pg16_evidence.py` 在专用测试库采集。

| 序号 | 范围要点 | 实现位置 | 证据 |
| --- | --- | --- | --- |
| R01 | 建立 referral_reports 表 | src/referral_normalize/models.py（ReferralReport）；migrations/versions/20261213_0001_referral_reports_and_prospect_keys.py | docs/logs/03-alembic-upgrade-sqlite.log；docs/logs/06-alembic-upgrade-sql.log；docs/checks/constraint-matrix.md |
| R02 | 建立 prospect_keys 表 | models.py（ProspectKey）；同一迁移文件 | docs/logs/03-alembic-upgrade-sqlite.log；docs/checks/constraint-matrix.md |
| R03 | 两表迁移可升级、可回滚 | 迁移 upgrade()/downgrade()；tests/test_migration.py | docs/logs/03；docs/logs/04；docs/logs/05；docs/logs/07-pg16-migrate.log（PostgreSQL 16.16 真实 upgrade→downgrade→upgrade）；tests/test_migration.py（10 条，PG 模式下在线执行） |
| R04 | reporter_type 取值 channel/referrer | models.py + CHECK ck_referral_reports_reporter_type | docs/checks/constraint-matrix.md；tests/test_models.py |
| R05 | reporter_id | models.py 列定义（UUID 非空） | docs/checks/constraint-matrix.md；docs/logs/08-demo-flow.log |
| R06 | prospect_company_name 存归一化值 | company_name.normalize_company_name + ReferralService.submit | docs/checks/company-names.csv；docs/logs/08-demo-flow.log |
| R07 | prospect_uscc 可空 | uscc.normalize_uscc（None 原样返回）+ 列 nullable=True | tests/test_uscc.py（21 条）；docs/logs/07-cli-normalize.log |
| R08 | prospect_contact_name | models 列 + submit 校验非空 | tests/test_service.py::test_submit_rejects_blank_contact_name |
| R09 | prospect_contact_phone_enc 加密存储 | crypto.EnvelopeCipher（随机 nonce + 认证标签） | tests/test_crypto.py（7 条）；tests/test_service.py::test_submit_keeps_plaintext_phone_out_of_every_column |
| R10 | prospect_phone_hash HMAC 哈希 | phone.normalize_phone_hash / hash_phone | docs/checks/phone-vectors.csv；docs/logs/07-cli-normalize.log |
| R11 | intended_product 四取值 | models.py + CHECK ck_referral_reports_intended_product | docs/checks/constraint-matrix.md |
| R12 | notes ≤ 500 | VARCHAR(500) + CHECK ck_referral_reports_notes_length + 服务层与 ORM 校验 | tests/test_service.py::test_submit_rejects_over_long_notes；tests/test_models.py 的 notes 长度用例 |
| R13 | reported_at 服务器时间、写入后不可改 | submit 写 clock()；ORM before_update 守卫 + 数据库触发器 | tests/test_models.py（ORM 与 SQL 两层）；tests/test_migration.py::test_migration_guards_reported_at_immutable；docs/logs/06-alembic-upgrade-sql.log（触发器 DDL）；docs/logs/08-pg16-ac34.log（真实 PG16 上 UPDATE reported_at 被 plpgsql 触发器以 SQLSTATE 23514 拒绝） |
| R14 | status 八个取值与流转 | enums.STATUS_TRANSITIONS + CHECK ck_referral_reports_status + can_transition 守卫 | tests/test_models.py 的非法流转用例；tests/test_service.py（19 条） |
| R15 | reject_reason_code | CHECK ck_referral_reports_reject_reason_code + rejected 必填约束 ck_referral_reports_rejected_needs_reason | docs/checks/constraint-matrix.md；tests/test_service.py::test_reject_sets_reason_and_deactivates_keys |
| R16 | protection_until | service.accept 写 reported_at + REFERRAL_PROTECTION_DAYS（默认 90） | tests/test_service.py::test_accept_locks_rule_version_and_sets_protection；docs/logs/08-demo-flow.log |
| R17 | protection_extended | service.extend_protection 置 True 并 +30 天 | tests/test_service.py::test_extend_protection_adds_configured_days |
| R18 | rule_version 受理时锁定 | accept 写入；ORM 守卫 + 触发器禁止受理后修改 | tests/test_models.py 的 rule_version 双层用例；docs/logs/08-demo-flow.log |
| R19 | crm_lead_id | service.convert 写 CRM 桩返回号，标识保持 active | tests/test_service.py::test_convert_keeps_keys_active_and_sets_crm_lead |
| R20 | prospect_keys.key_type 三取值 | CHECK ck_prospect_keys_key_type + build_keys | docs/checks/constraint-matrix.md；docs/logs/08-demo-flow.log |
| R21 | key_value 为归一化值，phone 存哈希 | build_keys 取报备单上的归一化名、信用代码与号码哈希 | tests/test_service.py::test_accept_locks_rule_version_and_sets_protection |
| R22 | report_id 关联报备单 | 外键 prospect_keys_report_id_fkey，ON DELETE CASCADE | docs/checks/constraint-matrix.md |
| R23 | is_active 与失效释放 | 驳回/撤回/过期时 deactivate_keys 置 False | tests/test_service.py::test_reject_sets_reason_and_deactivates_keys；docs/logs/08-demo-flow.log（active_keys=0） |
| R24 | (org_id,key_type,key_value) 在 is_active=true 时部分唯一 | Index uq_prospect_keys_active_org_type_value，unique=True，postgresql_where=is_active | docs/logs/06-alembic-upgrade-sql.log（WHERE is_active）；docs/logs/07-pg16-migrate.log（PG16 真实索引定义）；docs/logs/08-pg16-ac34.log（同 key 第二条 active 插入 SQLSTATE 23505）；tests/test_migration.py::test_partial_unique_index_only_covers_active_rows |
| R25 | normalize_company_name | company_name.py + suffixes.py + company_suffixes.json | docs/checks/company-names.csv（50 条）；tests/test_company_name.py（113 条，含 AC1 原文全角/半角括号等价用例） |
| R26 | normalize_uscc 转大写 + 校验位 | uscc.py（GB 32100-2015 加权模 31，两套实现交叉验证） | tests/test_uscc.py；docs/logs/07-cli-normalize.log（校验位错误返回 code=invalid_uscc） |
| R27 | normalize_phone 去 +86 与分隔符后算哈希 | phone.py | docs/checks/phone-vectors.csv（10 + 6）；tests/test_phone.py（24 条） |
| R28 | 后缀表可配置 | company_suffixes.json（version 2026.12.1，11 条）+ REFERRAL_SUFFIX_CONFIG | docs/logs/10-env-config.log；tests/test_company_name.py::test_suffix_table_is_configurable |
| R29 | 50 条虚构企业名单测 | tests/data/company_names.json（CN-01..CN-50） | docs/checks/company-names.csv |
| R30 | README | README.md | README.md |
| R31 | 统一业务列 id/org_id/site_id/审计/软删除 | db.py BusinessColumns，两表继承 | docs/checks/constraint-matrix.md |
| R32 | 配置与密钥只从环境变量读 | config.py、crypto.cipher_from_env、phone 取密钥 | docs/logs/10-env-config.log；.env.example |
| R33 | 依赖其他工单的接口用桩并在 README 写对接点 | stubs.py（CRM 商机、报备人解析） | README.md 对接点一节；tests/test_service.py::test_crm_stub_returns_stable_lead_id |

## 汇总

- 范围要点 33 条，逐条有实现与证据；
- 用例总数 210 条（`docs/logs/11-collect-tests.log` 与 `docs/checks/test-inventory.md`），
  实跑 `docs/logs/02-pytest.log` 与 `docs/logs/09-sqlite-pytest.log` 末行为 `210 passed`；
- 50 条企业名向量全部 PASS（`docs/checks/company-names.csv`），16 条号码向量全部 PASS
  （`docs/checks/phone-vectors.csv`）；
- 迁移在 SQLite 上实跑升级、current、降级；PostgreSQL 16.16 真实实例上实跑 `upgrade head → downgrade base →
  upgrade head` 三步均 exit 0（`docs/logs/07-pg16-migrate.log`），含 `CREATE UNIQUE INDEX ... WHERE is_active`
  与不可变字段触发器；AC3/AC4 的直接 SQL 复核与 pytest 12 条 PG 用例全部通过（`docs/logs/08-pg16-ac34.log`）；
  同一套 210 条用例在 PostgreSQL 16.16 上全量实跑通过（`docs/logs/12-pg16-pytest.log`，242.41s）。
