# 设计说明

## 1. 两张表与统一业务列

两张业务表都继承 `db.BusinessColumns`（UUID 主键、org_id、site_id、created_at/created_by、
updated_at、deleted_at 软删除），报备单再叠加本工单的业务列。`site_id` 允许为空，因为渠道报备
不一定绑定站点；`created_by` 记录发起人，便于审计。

`referral_reports`：reporter_type、reporter_id、prospect_company_name、prospect_uscc（可空）、
prospect_contact_name、prospect_contact_phone_enc、prospect_phone_hash、intended_product、notes、
reported_at、status、reject_reason_code、protection_until、protection_extended、rule_version、crm_lead_id。

`prospect_keys`：key_type、key_value、report_id（外键级联）、is_active。一行只放一个键，把
「企业名 / 信用代码 / 号码哈希」拆成三行，查重时按类型分别命中，互不干扰。

## 2. 部分唯一索引为什么这样建

报备单被驳回、撤回或过期后，同名或同号码的客户必须重新可被报备，因此唯一性不能落在
普通唯一索引上。实现是 `(org_id, key_type, key_value)` 上的**部分**唯一索引，谓词为 `is_active`：

```sql
CREATE UNIQUE INDEX uq_prospect_keys_active_org_type_value
    ON prospect_keys (org_id, key_type, key_value) WHERE is_active;
```

该 SQL 由 `alembic upgrade head --sql` 离线渲染 PostgreSQL 16 方言得到（见
`docs/logs/06-alembic-upgrade-sql.log`），并在真实 PostgreSQL 16.16 实例上经 Alembic 在线迁移创建；
`pg_indexes.indexdef` 实测包含 `WHERE is_active`（见 `docs/logs/07-pg16-migrate.log`）。同一谓词也在模型
`Index(... postgresql_where=text("is_active") sqlite_where=text("is_active"))` 上声明，所以 `create_all`
（测试入口）与迁移（生产入口）产出一致。PostgreSQL 上尝试插入同 org 同 key_type 同 key_value 的第二条
`is_active=true` 记录，被 `uq_prospect_keys_active_org_type_value` 以 SQLSTATE 23505 拒绝（见
`docs/logs/08-pg16-ac34.log`）；降级时先摘触发器再删函数，避免触发器对函数的依赖阻塞回滚。

## 3. 不可变字段的三层防护

1. 应用层：`ReferralService.submit` 用注入的 `clock()`（默认 `db.utcnow`）写 reported_at，不接受外部传入；
2. ORM 层：`models.guard_report_update` 在 before_update 时读 history，改 reported_at 抛
   `ImmutableFieldError`，受理后改 rule_version 抛 `RuleVersionLockedError`，非法状态流转抛
   `InvalidStatusTransitionError`；
3. 数据库层：PostgreSQL 用 `referral_reports_immutable_guard()` 触发器（ERRCODE 23514），SQLite 用两个
   `BEFORE UPDATE OF ...` 触发器，DDL 在 `ddl.py` 里只有一份，迁移与测试共用。PostgreSQL 16.16 实测：
   `trg_referral_reports_immutable` 绑定 `referral_reports_immutable_guard`，UPDATE `reported_at` 被拒并
   返回 `referral_reports.reported_at is immutable after insert`（SQLSTATE 23514，见
   `docs/logs/08-pg16-ac34.log`）；降级顺序为 DROP TRIGGER → DROP FUNCTION → DROP INDEX → DROP TABLE。

状态机在 `enums.STATUS_TRANSITIONS` 中集中定义：submitted 可去 accepted / 三种 rejected / withdrawn /
expired；accepted 可去 converted / withdrawn / expired，也可在复核发现重复或存量客户时回退驳回；
其余状态是终态。

## 4. 三个归一化函数

- `normalize_company_name`：NFKC 全半角统一 → 括号统一为半角圆括号 → 去掉全部空白 → 拉丁字母大写 →
  去首尾连接符 → 按后缀表**长度倒序**多轮剥离（默认最多 4 轮）。剥离轮数有限，避免「集团」被反复
  剥到主干为空；完全剥空时抛 `EmptyCompanyNameError`。
- `normalize_uscc`：转大写 → 长度 18、字符集 `0123456789ABCDEFGHJKLMNPQRTUWXY`、首位登记管理部门、
  校验位（31 制加权，rem = 31 - sum%31，31 视为 0）逐项校验；`None` 与空串返回 `None`，其余非法一律
  `InvalidUSCCError`。测试里用第二套独立实现交叉验证。
- `normalize_phone`：NFKC → 去掉非数字 → 去 `0086` / `86` 前缀 → 按 `1[3-9]` + 9 位数字校验；
  `hash_phone` 对归一化值做 HMAC-SHA256（上下文前缀 `referral.prospect.phone.v1:`），输出
  `hmac-sha256-v1:<64 hex>`。密钥只从 `REFERRAL_PHONE_HMAC_KEY` 读取，短于 16 字节直接报错。

## 5. 号码加密存储

`crypto.EnvelopeCipher` 用 HMAC-SHA256 计数器模式生成密钥流，再对密文做一次 HMAC 认证，密文格式为
`base64url(版本 | 16 字节随机 nonce | 密文 | 16 字节标签)`。每次加密随机 nonce，因此同一号码两次加密
结果不同；查找一律走 `prospect_phone_hash` 而非解密。密钥来自 `REFERRAL_LOCAL_ENC_KEY`，仓库中只有
示例值。

## 6. 配置来源

`ReferralSettings.from_env()` 读 `REFERRAL_PROTECTION_DAYS`、`REFERRAL_PROTECTION_EXTENSION_DAYS`、
`REFERRAL_RULE_VERSION`、`REFERRAL_PHONE_HMAC_KEY`、`REFERRAL_SUFFIX_CONFIG`。后缀表默认内置于
`company_suffixes.json`（version 2026.12.1，11 条），外部文件可整体替换，替换后版本号随文件走，
便于事后追溯「当时按哪一版后缀表剥的」。
