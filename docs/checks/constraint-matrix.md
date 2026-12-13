# 约束与索引清单（由模型 metadata 自动导出）

下表由 scripts/export_evidence.py 读取 SQLAlchemy 模型生成，与迁移产物在
tests/test_migration.py 中逐项比对。

## referral_reports

| 列 | 类型 | 可空 | 默认值 |
| --- | --- | --- | --- |
| reporter_type | VARCHAR(16) | 否 | - |
| reporter_id | CHAR(32) | 否 | - |
| prospect_company_name | VARCHAR(200) | 否 | - |
| prospect_uscc | VARCHAR(18) | 是 | - |
| prospect_contact_name | VARCHAR(100) | 否 | - |
| prospect_contact_phone_enc | VARCHAR(512) | 否 | - |
| prospect_phone_hash | VARCHAR(80) | 否 | - |
| intended_product | VARCHAR(32) | 否 | - |
| notes | VARCHAR(500) | 否 |  |
| reported_at | DATETIME | 否 | now() |
| status | VARCHAR(32) | 否 | submitted |
| reject_reason_code | VARCHAR(48) | 是 | - |
| protection_until | DATETIME | 是 | - |
| protection_extended | BOOLEAN | 否 | false |
| rule_version | VARCHAR(64) | 是 | - |
| crm_lead_id | VARCHAR(64) | 是 | - |
| id | CHAR(32) | 否 | - |
| org_id | CHAR(32) | 否 | - |
| site_id | CHAR(32) | 是 | - |
| created_at | DATETIME | 否 | now() |
| created_by | CHAR(32) | 是 | - |
| updated_at | DATETIME | 否 | now() |
| deleted_at | DATETIME | 是 | - |

| 类型 | 名称 | 定义 |
| --- | --- | --- |
| 约束 | ck_referral_reports_intended_product | `intended_product IN ('membership', 'office', 'event_partner', 'other')` |
| 约束 | ck_referral_reports_notes_length | `length(notes) <= 500` |
| 约束 | ck_referral_reports_reject_reason_code | `(reject_reason_code IS NULL) OR reject_reason_code IN ('duplicate_protection', 'existing_customer', 'invalid_identity', 'invalid_contact', 'outside_scope', 'insufficient_evidence', 'other')` |
| 约束 | ck_referral_reports_rejected_needs_reason | `(status NOT LIKE 'rejected%') OR (reject_reason_code IS NOT NULL)` |
| 约束 | ck_referral_reports_reporter_type | `reporter_type IN ('channel', 'referrer')` |
| 约束 | ck_referral_reports_status | `status IN ('submitted', 'accepted', 'rejected_duplicate', 'rejected_existing_customer', 'rejected_invalid', 'withdrawn', 'expired', 'converted')` |
| 约束 | referral_reports_pkey | `referral_reports_pkey` |
| 索引 | ix_referral_reports_org_id | `org_id` 唯一=否 |
| 索引 | ix_referral_reports_org_protection_until | `org_id, protection_until` 唯一=否 |
| 索引 | ix_referral_reports_org_status | `org_id, status` 唯一=否 |
| 索引 | ix_referral_reports_reported_at | `org_id, reported_at` 唯一=否 |

```sql
CREATE TABLE referral_reports (
	reporter_type VARCHAR(16) NOT NULL, 
	reporter_id CHAR(32) NOT NULL, 
	prospect_company_name VARCHAR(200) NOT NULL, 
	prospect_uscc VARCHAR(18), 
	prospect_contact_name VARCHAR(100) NOT NULL, 
	prospect_contact_phone_enc VARCHAR(512) NOT NULL, 
	prospect_phone_hash VARCHAR(80) NOT NULL, 
	intended_product VARCHAR(32) NOT NULL, 
	notes VARCHAR(500) DEFAULT '' NOT NULL, 
	reported_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL, 
	status VARCHAR(32) DEFAULT 'submitted' NOT NULL, 
	reject_reason_code VARCHAR(48), 
	protection_until DATETIME, 
	protection_extended BOOLEAN DEFAULT (0) NOT NULL, 
	rule_version VARCHAR(64), 
	crm_lead_id VARCHAR(64), 
	id CHAR(32) NOT NULL, 
	org_id CHAR(32) NOT NULL, 
	site_id CHAR(32), 
	created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL, 
	created_by CHAR(32), 
	updated_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL, 
	deleted_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_referral_reports_reporter_type CHECK (reporter_type IN ('channel', 'referrer')), 
	CONSTRAINT ck_referral_reports_intended_product CHECK (intended_product IN ('membership', 'office', 'event_partner', 'other')), 
	CONSTRAINT ck_referral_reports_status CHECK (status IN ('submitted', 'accepted', 'rejected_duplicate', 'rejected_existing_customer', 'rejected_invalid', 'withdrawn', 'expired', 'converted')), 
	CONSTRAINT ck_referral_reports_reject_reason_code CHECK ((reject_reason_code IS NULL) OR reject_reason_code IN ('duplicate_protection', 'existing_customer', 'invalid_identity', 'invalid_contact', 'outside_scope', 'insufficient_evidence', 'other')), 
	CONSTRAINT ck_referral_reports_rejected_needs_reason CHECK ((status NOT LIKE 'rejected%') OR (reject_reason_code IS NOT NULL)), 
	CONSTRAINT ck_referral_reports_notes_length CHECK (length(notes) <= 500)
)
```

## prospect_keys

| 列 | 类型 | 可空 | 默认值 |
| --- | --- | --- | --- |
| key_type | VARCHAR(16) | 否 | - |
| key_value | VARCHAR(256) | 否 | - |
| report_id | CHAR(32) | 否 | - |
| is_active | BOOLEAN | 否 | true |
| id | CHAR(32) | 否 | - |
| org_id | CHAR(32) | 否 | - |
| site_id | CHAR(32) | 是 | - |
| created_at | DATETIME | 否 | now() |
| created_by | CHAR(32) | 是 | - |
| updated_at | DATETIME | 否 | now() |
| deleted_at | DATETIME | 是 | - |

| 类型 | 名称 | 定义 |
| --- | --- | --- |
| 约束 | ck_prospect_keys_key_type | `key_type IN ('uscc', 'name', 'phone')` |
| 约束 | prospect_keys_pkey | `prospect_keys_pkey` |
| 约束 | prospect_keys_report_id_fkey | `prospect_keys_report_id_fkey` |
| 索引 | ix_prospect_keys_org_id | `org_id` 唯一=否 |
| 索引 | ix_prospect_keys_org_type | `org_id, key_type` 唯一=否 |
| 索引 | ix_prospect_keys_report_id | `report_id` 唯一=否 |
| 索引 | uq_prospect_keys_active_org_type_value | `org_id, key_type, key_value` 唯一=是 |

```sql
CREATE TABLE prospect_keys (
	key_type VARCHAR(16) NOT NULL, 
	key_value VARCHAR(256) NOT NULL, 
	report_id CHAR(32) NOT NULL, 
	is_active BOOLEAN DEFAULT (1) NOT NULL, 
	id CHAR(32) NOT NULL, 
	org_id CHAR(32) NOT NULL, 
	site_id CHAR(32), 
	created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL, 
	created_by CHAR(32), 
	updated_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL, 
	deleted_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_prospect_keys_key_type CHECK (key_type IN ('uscc', 'name', 'phone')), 
	FOREIGN KEY(report_id) REFERENCES referral_reports (id) ON DELETE CASCADE
)
```

