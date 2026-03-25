"""Astro POC 场景 Mock 数据。

包含两大场景：
1. DAU 场景 — 覆盖 2.2 用户故事全部 10 步，共 8 个 Skill Agent
2. 数据治理场景 — 一键式数据资产化治理，共 5 个 Skill Agent

后续替换真实 API 时，只需修改 mock_actions.py 中的 Action.run()，
这里的 mock 数据会被逐步替换为真实 API 返回。
"""

# ===== AssetDiscoveryAgent 返回数据 =====
ASSET_DISCOVERY_RESULT = {
    "status": "success",
    "data_source": "AstroDB-Production",
    "tables": [
        {
            "table_name": "ods_user_login_log",
            "schema": "ods",
            "description": "用户登录日志原始表",
            "fields": [
                {"name": "user_id", "type": "BIGINT", "comment": "用户唯一ID"},
                {"name": "login_time", "type": "TIMESTAMP", "comment": "登录时间"},
                {
                    "name": "platform",
                    "type": "VARCHAR(32)",
                    "comment": "登录平台(iOS/Android/Web)",
                },
                {
                    "name": "app_version",
                    "type": "VARCHAR(16)",
                    "comment": "应用版本号",
                },
                {
                    "name": "device_id",
                    "type": "VARCHAR(64)",
                    "comment": "设备唯一标识",
                },
                {"name": "ip_address", "type": "VARCHAR(45)", "comment": "登录IP"},
                {
                    "name": "dt",
                    "type": "VARCHAR(10)",
                    "comment": "分区字段，格式 yyyy-MM-dd",
                },
            ],
            "partitioned_by": "dt",
            "row_count_estimate": "约500万/天",
        },
        {
            "table_name": "ods_user_active_event",
            "schema": "ods",
            "description": "用户活跃事件流水表",
            "fields": [
                {"name": "user_id", "type": "BIGINT", "comment": "用户唯一ID"},
                {
                    "name": "event_time",
                    "type": "TIMESTAMP",
                    "comment": "事件发生时间",
                },
                {
                    "name": "event_type",
                    "type": "VARCHAR(32)",
                    "comment": "事件类型(page_view/click/search)",
                },
                {"name": "session_id", "type": "VARCHAR(64)", "comment": "会话ID"},
                {"name": "dt", "type": "VARCHAR(10)", "comment": "分区字段"},
            ],
            "partitioned_by": "dt",
            "row_count_estimate": "约2000万/天",
        },
        {
            "table_name": "dim_user_profile",
            "schema": "dim",
            "description": "用户画像维度表",
            "fields": [
                {"name": "user_id", "type": "BIGINT", "comment": "用户唯一ID"},
                {"name": "register_date", "type": "DATE", "comment": "注册日期"},
                {"name": "user_level", "type": "INT", "comment": "用户等级"},
                {"name": "channel", "type": "VARCHAR(32)", "comment": "获客渠道"},
            ],
        },
    ],
}

ASSET_DISCOVERY_VIEW = """## 数据资产发现结果

### 数据源: AstroDB-Production

| 表名 | Schema | 说明 | 分区 | 日均量 |
|------|--------|------|------|--------|
| ods_user_login_log | ods | 用户登录日志原始表 | dt | ~500万/天 |
| ods_user_active_event | ods | 用户活跃事件流水表 | dt | ~2000万/天 |
| dim_user_profile | dim | 用户画像维度表 | - | - |

### 推荐口径
- **DAU 定义**: 当日有登录或活跃事件的去重 user_id 数
- **主表**: `ods_user_login_log` UNION `ods_user_active_event`
- **去重键**: `user_id`
- **时间窗口**: `dt = '${bizdate}'`

> 请确认以上口径是否正确，确认后将继续生成 SQL 代码。
"""


# ===== BloodlineQueryAgent 返回数据（步骤4）=====
BLOODLINE_QUERY_RESULT = {
    "status": "success",
    "source_table": "ods_user_login_log",
    "target_indicator": "DAU",
    "target_dimensions": ["channel"],
    "existing_lineage": None,
    "matched_paths": [],
    "description": "未找到从 ods_user_login_log 到渠道 DAU 的现存加工链路",
}

BLOODLINE_QUERY_VIEW = """## 血缘查询结果

### 查询条件
- **源表**: `ods_user_login_log`
- **目标指标**: DAU（日活跃用户数）
- **目标维度**: 渠道（channel）

### 查询结论
- 从 `ods_user_login_log` 出发，**未找到**通往渠道 DAU 统计的已有加工链路
- 存量资产中也没有 `channel_dau` 相关指标

> 将进入差异分析，评估建设策略。
"""


# ===== GapAnalysisAgent 返回数据（步骤4）=====
GAP_ANALYSIS_RESULT = {
    "status": "success",
    "match_percentage": 0,
    "reusable_layers": [],
    "missing_layers": [
        {
            "layer": "DWD",
            "description": "用户登录日明细表",
            "table_name": "dwd_user_login_di",
        },
        {
            "layer": "DWS",
            "description": "渠道DAU日汇总表",
            "table_name": "dws_channel_dau_sd",
        },
    ],
    "strategy": "full_new",
    "strategy_description": (
        "无存量血缘匹配（匹配度 0%），需全新构建完整链路 ODS → DWD → DWS"
    ),
}

GAP_ANALYSIS_VIEW = """## 差异分析结论

| 分析项 | 结果 |
|--------|------|
| 可复用链路 | 无（匹配度 0%） |
| 需新建层级 | DWD 层（用户登录日明细）+ DWS 层（渠道 DAU 日汇总） |
| 建设策略 | **全新链路**（ODS → DWD → DWS） |

> Planner 决策依据：匹配度 < 50%，判定为全新链路建设。
"""


# ===== CodeGenerationAgent 返回数据 =====
CODE_GENERATION_RESULT = {
    "status": "success",
    "sql_type": "HiveSQL",
    "layers": {
        "dwd": {
            "table_name": "dwd_user_daily_active",
            "sql": (
                "-- DWD 层: 用户每日活跃明细宽表\n"
                "CREATE TABLE IF NOT EXISTS dwd.dwd_user_daily_active (\n"
                "    user_id       BIGINT    COMMENT '用户唯一ID',\n"
                "    login_count   INT       COMMENT '当日登录次数',\n"
                "    active_count  INT       COMMENT '当日活跃事件数',\n"
                "    first_login   TIMESTAMP COMMENT '当日首次登录时间',\n"
                "    last_active   TIMESTAMP COMMENT '当日最后活跃时间',\n"
                "    platform      VARCHAR(32) COMMENT '主要登录平台',\n"
                "    app_version   VARCHAR(16) COMMENT '最新应用版本',\n"
                "    dt            VARCHAR(10) COMMENT '业务日期'\n"
                ") COMMENT 'DAU 用户每日活跃明细'\n"
                "PARTITIONED BY (dt);\n"
                "\n"
                "INSERT OVERWRITE TABLE dwd.dwd_user_daily_active "
                "PARTITION (dt = '${bizdate}')\n"
                "SELECT\n"
                "    COALESCE(l.user_id, e.user_id) AS user_id,\n"
                "    COALESCE(l.login_cnt, 0) AS login_count,\n"
                "    COALESCE(e.active_cnt, 0) AS active_count,\n"
                "    l.first_login,\n"
                "    GREATEST(l.last_login, e.last_event) AS last_active,\n"
                "    l.main_platform AS platform,\n"
                "    l.latest_version AS app_version,\n"
                "    '${bizdate}' AS dt\n"
                "FROM (\n"
                "    SELECT user_id, COUNT(1) AS login_cnt,\n"
                "           MIN(login_time) AS first_login,\n"
                "           MAX(login_time) AS last_login,\n"
                "           MAX_BY(platform, login_time) AS main_platform,\n"
                "           MAX_BY(app_version, login_time) AS latest_version\n"
                "    FROM ods.ods_user_login_log WHERE dt = '${bizdate}'\n"
                "    GROUP BY user_id\n"
                ") l\n"
                "FULL OUTER JOIN (\n"
                "    SELECT user_id, COUNT(1) AS active_cnt,\n"
                "           MAX(event_time) AS last_event\n"
                "    FROM ods.ods_user_active_event WHERE dt = '${bizdate}'\n"
                "    GROUP BY user_id\n"
                ") e ON l.user_id = e.user_id;"
            ),
        },
        "dws": {
            "table_name": "dws_dau_summary",
            "sql": (
                "-- DWS 层: DAU 汇总统计\n"
                "CREATE TABLE IF NOT EXISTS dws.dws_dau_summary (\n"
                "    dt              VARCHAR(10) COMMENT '统计日期',\n"
                "    dau             BIGINT      COMMENT '日活跃用户数',\n"
                "    new_user_dau    BIGINT      COMMENT '新用户DAU',\n"
                "    return_user_dau BIGINT      COMMENT '回流用户DAU',\n"
                "    avg_login_count DOUBLE      COMMENT '人均登录次数',\n"
                "    platform_dist   VARCHAR(512) COMMENT '平台分布JSON'\n"
                ") COMMENT 'DAU 每日汇总'\n"
                "PARTITIONED BY (dt);\n"
                "\n"
                "INSERT OVERWRITE TABLE dws.dws_dau_summary "
                "PARTITION (dt = '${bizdate}')\n"
                "SELECT\n"
                "    '${bizdate}' AS dt,\n"
                "    COUNT(DISTINCT a.user_id) AS dau,\n"
                "    COUNT(DISTINCT CASE WHEN p.register_date = '${bizdate}' "
                "THEN a.user_id END) AS new_user_dau,\n"
                "    COUNT(DISTINCT CASE WHEN DATEDIFF('${bizdate}', "
                "p.register_date) > 30 THEN a.user_id END) AS return_user_dau,\n"
                "    AVG(a.login_count) AS avg_login_count,\n"
                "    CONCAT('{\"iOS\":', "
                "CAST(COUNT(DISTINCT CASE WHEN a.platform='iOS' "
                "THEN a.user_id END) AS STRING), "
                "',\"Android\":', "
                "CAST(COUNT(DISTINCT CASE WHEN a.platform='Android' "
                "THEN a.user_id END) AS STRING), "
                "',\"Web\":', "
                "CAST(COUNT(DISTINCT CASE WHEN a.platform='Web' "
                "THEN a.user_id END) AS STRING), "
                "'}') AS platform_dist\n"
                "FROM dwd.dwd_user_daily_active a\n"
                "LEFT JOIN dim.dim_user_profile p ON a.user_id = p.user_id\n"
                "WHERE a.dt = '${bizdate}';"
            ),
        },
    },
}

CODE_GENERATION_VIEW = """## SQL 代码生成完成

### DWD 层: `dwd.dwd_user_daily_active`
- **逻辑**: LOGIN 表 FULL JOIN 活跃事件表，按 user_id 聚合
- **字段**: user_id, login_count, active_count, first_login, last_active, platform, app_version

### DWS 层: `dws.dws_dau_summary`
- **逻辑**: 基于 DWD 宽表聚合 DAU/新用户/回流/人均登录/平台分布
- **输出**: dt, dau, new_user_dau, return_user_dau, avg_login_count, platform_dist

代码已生成，等待方案确认后进入调度配置。
"""


# ===== ScheduleAgent 返回数据 =====
SCHEDULE_RESULT = {
    "status": "success",
    "scheduler": "AstroScheduler",
    "tasks": [
        {
            "task_id": "dwd_user_daily_active_001",
            "task_name": "DAU-DWD层加工",
            "target_table": "dwd.dwd_user_daily_active",
            "cron": "0 2 * * *",
            "cron_desc": "每天凌晨 02:00",
            "dependencies": [
                "ods_user_login_log_ready",
                "ods_user_active_event_ready",
            ],
            "timeout_minutes": 60,
            "retry_count": 3,
            "retry_interval_minutes": 10,
            "alert_channels": ["飞书群", "邮件"],
            "owner": "data-platform-team",
        },
        {
            "task_id": "dws_dau_summary_001",
            "task_name": "DAU-DWS层汇总",
            "target_table": "dws.dws_dau_summary",
            "cron": "0 3 * * *",
            "cron_desc": "每天凌晨 03:00",
            "dependencies": ["dwd_user_daily_active_001"],
            "timeout_minutes": 30,
            "retry_count": 3,
            "retry_interval_minutes": 5,
            "alert_channels": ["飞书群", "邮件"],
            "owner": "data-platform-team",
        },
    ],
}

SCHEDULE_VIEW = """## 调度配置完成

| 任务名 | 目标表 | 调度频率 | 依赖 | 超时 | 重试 |
|--------|--------|----------|------|------|------|
| DAU-DWD层加工 | dwd.dwd_user_daily_active | 每天 02:00 | ODS登录+活跃就绪 | 60分钟 | 3次/间隔10分 |
| DAU-DWS层汇总 | dws.dws_dau_summary | 每天 03:00 | DWD加工完成 | 30分钟 | 3次/间隔5分 |

### 依赖链路
```
ODS登录日志 ──┐
              ├──> DWD用户活跃明细 ──> DWS DAU汇总
ODS活跃事件 ──┘
```
"""


# ===== PipelinePlanningAgent 返回数据（步骤5）=====
PIPELINE_PLANNING_RESULT = {
    "status": "success",
    "strategy": "full_new",
    "pipeline": {
        "ods": {
            "table_name": "ods_login_log",
            "status": "existing",
            "description": "原始登录日志",
            "fields": [
                "user_id",
                "channel",
                "login_time",
                "device_id",
                "ip",
            ],
        },
        "dwd": {
            "table_name": "dwd_user_login_di",
            "status": "new",
            "description": "清洗去重，过滤测试账号，生成日粒度明细",
            "fields": [
                "user_id",
                "channel",
                "login_date",
                "login_cnt",
                "first_login_time",
                "last_login_time",
            ],
            "naming_convention": (
                "dwd(明细层) + user_login(业务语义) + di(Daily Increment 日增量)"
            ),
        },
        "dws": {
            "table_name": "dws_channel_dau_sd",
            "status": "new",
            "description": "按渠道+日期聚合，计算 DAU",
            "fields": ["channel", "stat_date", "dau_cnt", "update_time"],
            "naming_convention": (
                "dws(汇总层) + channel_dau(业务语义) + sd(Summary Daily 日汇总)"
            ),
        },
    },
    "schedule_plan": {
        "execution_time": "01:00",
        "dependency_chain": "DWD → DWS",
        "retry_count": 3,
        "alert_on_failure": True,
    },
}

PIPELINE_PLANNING_VIEW = """## 链路规划方案

### 数据链路
```
ods_login_log ──清洗去重──▶ dwd_user_login_di ──按渠道聚合──▶ dws_channel_dau_sd
  (已有)          过滤测试账号       (新建)         COUNT(DISTINCT)     (新建)
```

### 各层设计明细

| 层级 | 表名 | 状态 | 核心职责 | 字段设计 |
|------|------|------|----------|----------|
| ODS | `ods_login_log` | 已有 | 原始登录日志 | user_id, channel, login_time, device_id, ip |
| DWD | `dwd_user_login_di` | 🆕新建 | 清洗去重，过滤测试账号 | user_id, channel, login_date, login_cnt, first_login_time, last_login_time |
| DWS | `dws_channel_dau_sd` | 🆕新建 | 按渠道+日期聚合 DAU | channel, stat_date, dau_cnt, update_time |

### 调度计划
- 执行时间：每日凌晨 01:00
- 依赖链：DWD → DWS
- 失败自动重试 3 次并告警

> ⚠️ **需要你确认后才会开始生成代码和部署调度。** 确认方案是否 OK？
"""


# ===== AssetPublishAgent 返回数据 =====
ASSET_PUBLISH_RESULT = {
    "status": "success",
    "catalog": "AstroCatalog",
    "published_assets": [
        {
            "asset_id": "asset_dwd_user_daily_active",
            "table_name": "dwd.dwd_user_daily_active",
            "asset_name": "用户每日活跃明细",
            "business_domain": "用户增长",
            "data_level": "DWD",
            "owner": "data-platform-team",
            "security_level": "C2-内部",
            "update_frequency": "T+1",
            "tags": ["DAU", "用户活跃", "核心指标"],
        },
        {
            "asset_id": "asset_dws_dau_summary",
            "table_name": "dws.dws_dau_summary",
            "asset_name": "DAU 每日汇总统计",
            "business_domain": "用户增长",
            "data_level": "DWS",
            "owner": "data-platform-team",
            "security_level": "C2-内部",
            "update_frequency": "T+1",
            "tags": ["DAU", "汇总统计", "核心指标"],
        },
    ],
}

ASSET_PUBLISH_VIEW = """## 数据资产发布完成

| 资产名称 | 表名 | 层级 | 业务域 | 安全等级 | 标签 |
|----------|------|------|--------|----------|------|
| 用户每日活跃明细 | dwd.dwd_user_daily_active | DWD | 用户增长 | C2-内部 | DAU, 用户活跃 |
| DAU 每日汇总统计 | dws.dws_dau_summary | DWS | 用户增长 | C2-内部 | DAU, 汇总统计 |

资产已登记至 AstroCatalog，可通过数据地图搜索使用。
"""


# ===== BloodlineBuilderAgent 返回数据（步骤10·异步）=====
BLOODLINE_BUILDER_RESULT = {
    "status": "success",
    "async": True,
    "lineage_id": "lineage_channel_dau_001",
    "lineage_path": "ods_login_log → dwd_user_login_di → dws_channel_dau_sd",
    "table_lineage": [
        {"source": "ods_login_log", "target": "dwd_user_login_di"},
        {"source": "dwd_user_login_di", "target": "dws_channel_dau_sd"},
    ],
    "field_lineage": [
        {
            "source": "ods_login_log.user_id",
            "target": "dwd_user_login_di.user_id",
        },
        {
            "source": "ods_login_log.channel",
            "target": "dwd_user_login_di.channel",
        },
        {
            "source": "ods_login_log.login_time",
            "target": "dwd_user_login_di.login_date",
        },
        {
            "source": "dwd_user_login_di.user_id",
            "target": "dws_channel_dau_sd.dau_cnt",
        },
        {
            "source": "dwd_user_login_di.channel",
            "target": "dws_channel_dau_sd.channel",
        },
    ],
    "description": "血缘关系已异步入库，新链路可被未来类似需求发现和复用",
}

BLOODLINE_BUILDER_VIEW = """## 血缘构建完成（异步）

### 表级血缘
```
ods_login_log → dwd_user_login_di → dws_channel_dau_sd
```

### 字段级血缘
| 源字段 | 目标字段 |
|--------|----------|
| ods_login_log.user_id | dwd_user_login_di.user_id |
| ods_login_log.channel | dwd_user_login_di.channel |
| ods_login_log.login_time | dwd_user_login_di.login_date |
| dwd_user_login_di.user_id | dws_channel_dau_sd.dau_cnt |
| dwd_user_login_di.channel | dws_channel_dau_sd.channel |

> 血缘已入库，未来类似需求可自动发现可复用链路。
"""


# =============================================================================
# 数据治理场景 Mock 数据
# 场景：一键式数据资产化治理（contract_info 合同信息表）
# 流程：语义补全 → 数据标准落标 → 数据质量检查 → 资产打标 → 资产挂载上架
# =============================================================================


# ===== SemanticCompletionAgent 返回数据（第1步：语义补全）=====
SEMANTIC_COMPLETION_RESULT = {
    "status": "success",
    "table_name": "contract_info",
    "table_comment": "合同信息表",
    "total_fields": 45,
    "completed_fields": 38,
    "recommendations": [
        {"field_name": "contract_no", "recommended_comment": "合同编号"},
        {"field_name": "sign_date", "recommended_comment": "签约日期"},
        {"field_name": "cust_id", "recommended_comment": "客户编号"},
        {"field_name": "cust_type", "recommended_comment": "客户类型"},
        {"field_name": "contract_amt", "recommended_comment": "合同金额"},
        {"field_name": "sign_party", "recommended_comment": "签约方"},
        {"field_name": "maturity_date", "recommended_comment": "到期日期"},
        {"field_name": "contract_status", "recommended_comment": "合同状态"},
        {"field_name": "currency_code", "recommended_comment": "币种代码"},
        {"field_name": "branch_id", "recommended_comment": "机构编号"},
        {"field_name": "product_code", "recommended_comment": "产品代码"},
        {"field_name": "interest_rate", "recommended_comment": "利率"},
        {"field_name": "guarantee_type", "recommended_comment": "担保方式"},
        {"field_name": "repayment_method", "recommended_comment": "还款方式"},
        {"field_name": "loan_purpose", "recommended_comment": "贷款用途"},
        {"field_name": "approval_date", "recommended_comment": "审批日期"},
        {"field_name": "approval_amt", "recommended_comment": "审批金额"},
        {"field_name": "drawdown_date", "recommended_comment": "放款日期"},
        {"field_name": "drawdown_amt", "recommended_comment": "放款金额"},
        {"field_name": "outstanding_bal", "recommended_comment": "剩余本金"},
        {"field_name": "overdue_flag", "recommended_comment": "逾期标志"},
        {"field_name": "overdue_days", "recommended_comment": "逾期天数"},
        {"field_name": "five_class", "recommended_comment": "五级分类"},
        {"field_name": "mgr_id", "recommended_comment": "客户经理编号"},
        {"field_name": "mgr_name", "recommended_comment": "客户经理姓名"},
        {"field_name": "dept_id", "recommended_comment": "部门编号"},
        {"field_name": "contract_type", "recommended_comment": "合同类型"},
        {"field_name": "term_months", "recommended_comment": "期限(月)"},
        {"field_name": "pledge_value", "recommended_comment": "质押物价值"},
        {"field_name": "guarantor_name", "recommended_comment": "担保人名称"},
        {"field_name": "co_borrower_id", "recommended_comment": "共同借款人编号"},
        {"field_name": "early_repay_flag", "recommended_comment": "提前还款标志"},
        {"field_name": "penalty_rate", "recommended_comment": "罚息利率"},
        {"field_name": "grace_days", "recommended_comment": "宽限天数"},
        {"field_name": "last_repay_date", "recommended_comment": "最近还款日期"},
        {"field_name": "next_repay_date", "recommended_comment": "下次还款日期"},
        {"field_name": "create_time", "recommended_comment": "创建时间"},
        {"field_name": "update_time", "recommended_comment": "更新时间"},
    ],
    "inference_basis": "基于字段名称语义分析、采样数据特征和银行合同业务领域知识推理生成",
}

SEMANTIC_COMPLETION_VIEW = """## 语义补全结果

### 数据表：contract_info
- **推荐表注释**: 合同信息表
- **字段注释补全**: 38 / 45 个字段（原缺失 38 个，已全部补全）

### 推荐结果（部分预览）

| 字段名 | 推荐中文名 |
|--------|-----------|
| contract_no | 合同编号 |
| sign_date | 签约日期 |
| cust_id | 客户编号 |
| cust_type | 客户类型 |
| contract_amt | 合同金额 |
| sign_party | 签约方 |
| maturity_date | 到期日期 |

### 推理依据
基于字段名称语义分析、采样数据特征和银行合同业务领域知识推理生成。

> ✅ 所有推荐已自动推送至 TDS
"""


# ===== DataStandardAgent 返回数据（第2步：数据标准落标）=====
DATA_STANDARD_RESULT = {
    "status": "success",
    "table_name": "contract_info",
    "standard_reference": "《银行数据标准定义规范》",
    "total_fields": 45,
    "mapped_fields": 45,
    "mappings": [
        {
            "field_name": "contract_no",
            "standard_code": "STD_CN_001",
            "standard_name": "合同编号",
            "standard_definition": "唯一标识一份合同的编号",
        },
        {
            "field_name": "sign_date",
            "standard_code": "STD_SD_003",
            "standard_name": "签约日期",
            "standard_definition": "合同双方签订合同的日期",
        },
        {
            "field_name": "cust_id",
            "standard_code": "STD_CI_007",
            "standard_name": "客户编号",
            "standard_definition": "签约客户的唯一标识",
        },
        {
            "field_name": "cust_type",
            "standard_code": "STD_CT_012",
            "standard_name": "客户类型",
            "standard_definition": "客户的分类，如个人/企业",
        },
        {
            "field_name": "contract_amt",
            "standard_code": "STD_CA_025",
            "standard_name": "合同金额",
            "standard_definition": "合同约定的总金额",
        },
        {
            "field_name": "sign_party",
            "standard_code": "STD_SP_018",
            "standard_name": "签约方",
            "standard_definition": "合同的签订方主体",
        },
        {
            "field_name": "maturity_date",
            "standard_code": "STD_MD_031",
            "standard_name": "到期日期",
            "standard_definition": "合同的到期日期",
        },
    ],
}

DATA_STANDARD_VIEW = """## 数据标准落标结果

### 对照标准：《银行数据标准定义规范》
- **落标覆盖率**: 45 / 45 个字段（100%）

### 标准关联结果（部分预览）

| 字段名 | 标准编号 | 标准名称 | 标准业务含义 |
|--------|---------|---------|------------|
| contract_no | STD_CN_001 | 合同编号 | 唯一标识一份合同的编号 |
| sign_date | STD_SD_003 | 签约日期 | 合同双方签订合同的日期 |
| cust_id | STD_CI_007 | 客户编号 | 签约客户的唯一标识 |
| cust_type | STD_CT_012 | 客户类型 | 客户的分类，如个人/企业 |
| contract_amt | STD_CA_025 | 合同金额 | 合同约定的总金额 |
| sign_party | STD_SP_018 | 签约方 | 合同的签订方主体 |
| maturity_date | STD_MD_031 | 到期日期 | 合同的到期日期 |

> ✅ 45 个字段已关联数据标准并推送至 TDS
"""


# ===== DataQualityAgent 返回数据（第3步：数据质量检查）=====
DATA_QUALITY_RESULT = {
    "status": "success",
    "table_name": "contract_info",
    "total_records": 128456,
    "pass_rate": 98.7,
    "issue_records": 1659,
    "quality_rules": [
        {
            "rule_id": "QR_001",
            "rule_type": "必填检查",
            "fields": ["contract_no", "sign_date", "cust_id"],
            "description": "关键字段不允许为空",
        },
        {
            "rule_id": "QR_002",
            "rule_type": "格式检查",
            "fields": ["contract_no"],
            "description": "合同编号格式校验（字母+数字组合）",
        },
        {
            "rule_id": "QR_003",
            "rule_type": "范围检查",
            "fields": ["contract_amt"],
            "description": "合同金额必须大于0",
        },
        {
            "rule_id": "QR_004",
            "rule_type": "一致性检查",
            "fields": ["cust_id"],
            "description": "客户编号关联客户主数据",
        },
        {
            "rule_id": "QR_005",
            "rule_type": "逻辑检查",
            "fields": ["sign_date", "maturity_date"],
            "description": "签约日期不晚于到期日期",
        },
    ],
    "issues": [
        {
            "issue_type": "空值检查",
            "count": 892,
            "percentage": 53.8,
            "sample_field": "contract_no",
        },
        {
            "issue_type": "格式检查",
            "count": 521,
            "percentage": 31.4,
            "sample_field": "sign_date",
        },
        {
            "issue_type": "关联检查",
            "count": 246,
            "percentage": 14.8,
            "sample_field": "cust_id",
        },
    ],
}

DATA_QUALITY_VIEW = """## 数据质量检查结果

### 数据表：contract_info
- **记录数**: 128,456 条
- **通过率**: 98.7%
- **问题记录**: 1,659 条

### 自动生成的质量规则

| 规则编号 | 规则类型 | 涉及字段 | 说明 |
|---------|---------|---------|------|
| QR_001 | 必填检查 | contract_no, sign_date, cust_id | 关键字段不允许为空 |
| QR_002 | 格式检查 | contract_no | 合同编号格式校验 |
| QR_003 | 范围检查 | contract_amt | 合同金额必须大于0 |
| QR_004 | 一致性检查 | cust_id | 客户编号关联客户主数据 |
| QR_005 | 逻辑检查 | sign_date, maturity_date | 签约日期不晚于到期日期 |

### 问题分布

| 问题类型 | 数量 | 占比 | 示例字段 |
|---------|------|------|---------|
| 空值检查 | 892 条 | 53.8% | contract_no |
| 格式检查 | 521 条 | 31.4% | sign_date |
| 关联检查 | 246 条 | 14.8% | cust_id |

> ⚠️ 发现数据质量问题，建议修复后继续执行
"""


# ===== AssetTaggingAgent 返回数据（第4步：资产打标）=====
ASSET_TAGGING_RESULT = {
    "status": "success",
    "table_name": "contract_info",
    "tag_reference": "《银行数据标签体系》",
    "total_tags": 8,
    "tags": [
        {
            "tag_name": "合同管理",
            "tag_category": "业务域",
            "confidence": "高",
            "reason": "表名和注释明确提到合同信息",
        },
        {
            "tag_name": "财务共享",
            "tag_category": "业务线",
            "confidence": "高",
            "reason": "包含金额字段，属于财务业务",
        },
        {
            "tag_name": "内部数据",
            "tag_category": "敏感级别",
            "confidence": "高",
            "reason": "不涉及外部敏感数据",
        },
        {
            "tag_name": "明细层",
            "tag_category": "数据层级",
            "confidence": "高",
            "reason": "包含详细交易记录",
        },
        {
            "tag_name": "周更新",
            "tag_category": "更新频率",
            "confidence": "中",
            "reason": "建议根据实际更新频率调整",
        },
        {
            "tag_name": "信贷业务",
            "tag_category": "业务域",
            "confidence": "高",
            "reason": "包含贷款用途、利率、五级分类等信贷特征字段",
        },
        {
            "tag_name": "客户关联",
            "tag_category": "数据关系",
            "confidence": "高",
            "reason": "包含客户编号，可关联客户主数据",
        },
        {
            "tag_name": "风险管理",
            "tag_category": "业务域",
            "confidence": "中",
            "reason": "包含逾期标志、五级分类等风控字段",
        },
    ],
}

ASSET_TAGGING_VIEW = """## 资产打标结果

### 对照标准：《银行数据标签体系》
- **推荐标签数**: 8 个

### 业务标签推荐

| 标签名 | 标签分类 | 置信度 | 推荐理由 |
|--------|---------|--------|---------|
| 合同管理 | 业务域 | 高 | 表名和注释明确提到合同信息 |
| 财务共享 | 业务线 | 高 | 包含金额字段，属于财务业务 |
| 内部数据 | 敏感级别 | 高 | 不涉及外部敏感数据 |
| 明细层 | 数据层级 | 高 | 包含详细交易记录 |
| 周更新 | 更新频率 | 中 | 建议根据实际更新频率调整 |
| 信贷业务 | 业务域 | 高 | 包含贷款用途、利率等信贷特征 |
| 客户关联 | 数据关系 | 高 | 包含客户编号，可关联客户主数据 |
| 风险管理 | 业务域 | 中 | 包含逾期标志、五级分类等风控字段 |

> ✅ 8 个业务标签已生成并推送至 TDS
"""


# ===== AssetMountingAgent 返回数据（第5步：资产挂载上架）=====
ASSET_MOUNTING_RESULT = {
    "status": "success",
    "table_name": "contract_info",
    "catalog_reference": "《集团资产编目体系》",
    "mounted_catalog": "财务共享/合同管理/合同信息",
    "catalog_levels": [
        {"level": 1, "name": "财务共享", "description": "财务共享中心数据资产"},
        {"level": 2, "name": "合同管理", "description": "合同管理业务数据"},
        {"level": 3, "name": "合同信息", "description": "合同信息明细数据"},
    ],
    "publish_status": "已触发上架流程",
    "asset_url": "https://tds.example.com/catalog/finance/contract/contract_info",
    "governance_summary": {
        "semantic_completion": {"table_comment": 1, "field_comments": 38},
        "data_standard": {"mapped_fields": 45},
        "data_quality": {"pass_rate": 99.9, "rules_count": 5},
        "asset_tagging": {"tags_count": 8},
        "asset_mounting": {"catalog": "财务共享/合同管理/合同信息"},
    },
    "quality_score": {
        "overall": 92.5,
        "semantic_integrity": 95,
        "standard_compliance": 100,
        "data_quality": 85,
        "discoverability": 90,
        "availability": 95,
    },
}

ASSET_MOUNTING_VIEW = """## 资产挂载上架结果

### 推荐编目

| 数据表 | 推荐编目 | 推荐理由 |
|--------|---------|---------|
| contract_info | 财务共享/合同管理/合同信息 | 表注释提到"合同信息"，与"合同管理"编目高度匹配 |

### 治理结果概要

| 治理项 | 治理前 | 治理后 | 提升 |
|--------|--------|--------|------|
| 表注释完整度 | 0% (0/1) | 100% (1/1) | +100% |
| 字段注释完整度 | 15.6% (7/45) | 100% (45/45) | +84.4% |
| 数据标准落标 | 0% (0/45) | 100% (45/45) | +100% |
| 质量检查 | 未执行 | 99.9% | 已执行 |
| 业务标签 | 0个 | 8个 | +8个 |
| 资产目录 | 未挂载 | 已挂载 | 已上架 |

### 数据质量评分：A+ (92.5分)

| 评分维度 | 得分 |
|---------|------|
| 语义完整性 | 95 |
| 标准符合度 | 100 |
| 数据质量 | 85 |
| 可发现性 | 90 |
| 可用性 | 95 |

> ✅ contract_info 表已成功上架至数据商城！
"""
