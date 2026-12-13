# referral-normalize

会员空间平台「报备单数据模型与客户标识归一化」的参考实现：两张业务表及其迁移、三个归一化函数、
可配置后缀表、50 条虚构企业名向量与回归测试。全部示例数据均为虚构，不包含任何真实企业、客户或个人信息。

## 能力概览

- `referral_reports`：报备单主表，覆盖报备人、客户主体、意向产品、备注、报备时间、状态机、
  驳回原因、保护期、规则版本与 CRM 商机号；
- `prospect_keys`：客户标识表，一行一个键，`(org_id, key_type, key_value)` 在 `is_active` 时唯一；
- 归一化：`normalize_company_name` / `normalize_uscc` / `normalize_phone`，号码另附 HMAC 哈希；
- 受理流程：`ReferralService` 提供提交、受理、驳回、撤回、过期、转化与保护期延长；
- 迁移：Alembic 单版本迁移，可升级可回滚，PostgreSQL 16 与 SQLite 均支持。

## 目录

```text
src/referral_normalize/   业务代码（模型、归一化、服务、加密、DDL、命令行）
migrations/               Alembic 迁移与 env.py
tests/                    209 条用例与 50 / 6 / 16 条虚构向量
scripts/                  证据生成脚本（日志、CSV、约束清单、演示流程）
docs/                     设计说明、需求对照、证据文件
```

## 本地运行

```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                            # 仅示例值，生产由部署平台注入
```

迁移（连接串只从 `DATABASE_URL` 读取）：

```bash
python -m alembic upgrade head        # 建表 + 部分唯一索引 + 不可变字段触发器
python -m alembic current             # 应输出 20261213_0001 (head)
python -m alembic downgrade base      # 回滚：先删触发器再删表
python -m alembic upgrade head --sql  # 离线渲染静态 SQL，不连库
```

测试与证据：

```bash
python -m pytest -v --no-header -p no:randomly
python scripts/export_evidence.py     # docs/checks 下的 CSV 与约束清单
python scripts/demo_flow.py           # 提交→受理→重复拦截→延长→转化→驳回→终态
cmd /c scripts\run_all_logs.cmd       # 一次性重跑全部命令并写入 docs/logs
```

`scripts/run_all_logs.cmd` 只使用本机示例密钥（脚本内写定的 demo 值），因此证据日志可被任何人复现；
真实环境的密钥不进仓库。

## 归一化规则速查

| 函数 | 输入示例 | 输出 | 说明 |
| --- | --- | --- | --- |
| normalize_company_name | `杭州 云杉（控股） 有限公司` | `杭州云杉(控股)` | 去空白、括号统一、按后缀表多轮剥离 |
| normalize_uscc | `91999999ma0000001n` | `91999999MA0000001N` | 转大写并校验校验位 |
| normalize_phone | `+86 199 0000 0001` | `19900000001` | 去国家码与分隔符 |
| normalize_phone_hash | `199 0000 0001` | `hmac-sha256-v1:<64 hex>` | HMAC-SHA256，密钥取自环境变量 |

## 后缀表配置

默认表在 `src/referral_normalize/company_suffixes.json`，含 `股份有限公司`、`有限责任公司`、
`集团有限公司`、`股份公司`、`有限公司`、`有限合伙`、`分公司`、`集团`、`控股`、`实业`、`公司` 共 11 条，
版本号 `2026.12.1`。要替换整表，把 `REFERRAL_SUFFIX_CONFIG` 指向新的 JSON 文件即可；剥离时按后缀
长度倒序命中，最多 4 轮，剥空直接报错。

## 对接点（依赖其他工单的接口，本仓库用桩）

| 对接点 | 桩函数 | 行为 | 生产替换方式 |
| --- | --- | --- | --- |
| CRM 商机 | `stubs.create_crm_lead(report)` | 返回 `crm_lead_id = stub-crm-<sha256 前 12 位>`，幂等 | 由 CRM 工单提供真实建商机接口，`convert()` 改为调用后写入真实编号 |
| 报备人解析 | `stubs.resolve_reporter(reporter_type, external_ref)` | 用 uuid5 生成稳定 UUID | 由渠道/转介绍人工单按外部编号查真实账号 |

两个桩都不联网、不落外部数据。

## 证据文件

| 文件 | 内容 |
| --- | --- |
| `docs/design.md` | 表结构、部分唯一索引、三层不可变防护、归一化算法与加密方案 |
| `docs/requirement-matrix.md` | 需求要点 × 实现 × 证据 对照表（33 条） |
| `docs/checks/company-names.csv` | 50 条企业名向量与逐条结果 |
| `docs/checks/phone-vectors.csv` | 10 条有效 + 6 条无效号码向量 |
| `docs/checks/constraint-matrix.md` | 两表列、约束、索引清单（模型导出） |
| `docs/checks/test-inventory.md` | pytest 实采的 209 条用例清单 |
| `docs/logs/` | 版本、pytest、迁移升级/回滚/离线 SQL、命令行、演示流程、配置、用例采集的真实输出 |

## 测试规模

| 文件 | 条数 |
| --- | --- |
| tests/test_company_name.py | 112 |
| tests/test_phone.py | 24 |
| tests/test_uscc.py | 21 |
| tests/test_service.py | 19 |
| tests/test_models.py | 16 |
| tests/test_migration.py | 10 |
| tests/test_crypto.py | 7 |
| 合计 | 209 |

## 环境

Python 3.11+、SQLAlchemy 2.0、Alembic 1.14、PostgreSQL 16（测试与本地演示可用 SQLite）。
本仓库的实测报告见 `docs/logs/02-pytest.log`（209 passed）与 `docs/logs/06-alembic-upgrade-sql.log`
（PostgreSQL 16 方言 DDL）。
