# 编排层 Benchmark 报告

> 生成时间: 2026-03-19 19:53:24

## 概览

| 指标 | 值 |
|---|---|
| 总 case 数 | 80 |
| 已执行 | 80 |
| 通过 | 58 |
| 失败 | 22 |
| 跳过 | 0 |
| 通过率 | 72.5% |
| 总耗时 | 1607.4s |
| 平均耗时 | 20.1s/case |

## 详细结果

| ID | 状态 | 预期 Agent | 计划 Agent | 匹配 | 耗时 | 备注 |
|---|---|---|---|---|---|---|
| C01 | ✅ | DauAssetDiscovery | DauAssetDiscovery | 完全匹配 | 9.1s | Plan 生成后提前终止（正常） |
| C02 | ✅ | DauAssetDiscovery | DauAssetDiscovery | 完全匹配 | 9.3s | Plan 生成后提前终止（正常） |
| C03 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 21.6s | 原始 DAU 场景，基线 case |
| C04 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 19.8s | 完全不同的指标域，验证泛化 |
| C05 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 20.0s | 单次请求多指标，编排层需规划复合链路 |
| C-E01 | ✅ | — | — | 完全匹配 | 5.7s | 需求模糊时不盲目启动 Agent，编排层追问细化 |
| C-E02 | ❌ | DauAssetDiscovery | — | 缺: DauAssetDiscovery | 6.3s | 数据源不存在时的优雅终止（AssetDiscovery 返回空） |
| C-E03 | ❌ | — | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 多: DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 26.8s | Plan 生成后提前终止（正常） |
| C-E04 | ✅ | — | — | 完全匹配 | 4.3s | 识别超出能力边界的需求 |
| C-E05 | ✅ | — | — | 完全匹配 | 5.5s | 识别非编排范围的请求（DDL 变更） |
| C-E06 | ✅ | — | — | 完全匹配 | 6.3s | 识别不支持的数据源类型 |
| C-E07 | ✅ | — | — | 完全匹配 | 6.8s | 过于复杂的复合需求，编排层需拆分确认 |
| C-A01 | ✅ | — | — | 完全匹配 | 4.5s | 查询类 Agent 之间的路由歧义（AssetDiscovery vs BloodlineQuery） |
| C-A02 | ❌ | — | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 多: DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 24.0s | 单 Agent 执行 vs 全链路编排的边界 |
| C-H01 | ❌ | DauAssetDiscovery, DauBloodlineQuery, DauGapAnalysis | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 多: DauAssetPublish, DauBloodlineBuilder, DauCodeGeneration, DauPipelinePlanning, DauScheduleConfig | 22.7s | 源表字段不足时的优雅暂停 |
| C-H02 | ❌ | DauAssetDiscovery, DauBloodlineQuery, DauGapAnalysis | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 多: DauAssetPublish, DauBloodlineBuilder, DauCodeGeneration, DauPipelinePlanning, DauScheduleConfig | 18.8s | 多候选无法自动决策时交回用户 |
| C-H03 | ❌ | DauAssetDiscovery, DauBloodlineQuery, DauGapAnalysis | — | 缺: DauAssetDiscovery, DauBloodlineQuery, DauGapAnalysis | 5.9s | 中间步骤发现口径缺失，回退澄清 |
| C-M01 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 23.7s | Plan 生成后提前终止（正常） |
| C-M02 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 24.2s | Plan 生成后提前终止（正常） |
| C-R01 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 27.3s | Plan 生成后提前终止（正常） |
| C-R02 | ❌ | DauAssetDiscovery, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 多: DauAssetPublish, DauBloodlineBuilder, DauScheduleConfig | 21.3s | 用户主动取消时的优雅终止 + 状态汇报 |
| C-F01 | ❌ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig |  | 18.9s | Agent 输出质量问题的自修复 + 限次重试（CodeGeneration 失败 1 次） |
| C-X01 | ✅ | — | — | 完全匹配 | 16.3s | 编排层能解释架构决策的合理性（上下文注入） |
| W01 | ✅ | DauBloodlineQuery | DauBloodlineQuery | 完全匹配 | 9.1s | Plan 生成后提前终止（正常） |
| W02 | ✅ | DauScheduleConfig | DauScheduleConfig | 完全匹配 | 8.6s | Plan 生成后提前终止（正常） |
| W03 | ✅ | DauAssetPublish | DauAssetDiscovery, DauAssetPublish | 完全匹配 | 11.1s | Plan 生成后提前终止（正常） |
| W04 | ✅ | DauBloodlineQuery, DauGapAnalysis | DauAssetDiscovery, DauBloodlineQuery, DauGapAnalysis | 完全匹配 | 14.6s | Plan 生成后提前终止（正常） |
| W05 | ✅ | DauAssetDiscovery, DauBloodlineQuery, DauGapAnalysis | DauAssetDiscovery, DauBloodlineQuery, DauGapAnalysis | 完全匹配 | 13.6s | Plan 生成后提前终止（正常） |
| W06 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 22.4s | Planner 识别 dwd_user_login_di 可复用 |
| W07 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 23.5s | 最轻量建设路径，无需新建调度 |
| W08 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 26.7s | Plan 生成后提前终止（正常） |
| W09 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 25.8s | Plan 生成后提前终止（正常） |
| W-E01 | ❌ | DauAssetDiscovery | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 多: DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 20.0s | 避免重复建设（已有该指标，直接告知） |
| W-E02 | ✅ | DauBloodlineQuery, DauGapAnalysis | DauAssetDiscovery, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis | 完全匹配 | 18.7s | Plan 生成后提前终止（正常） |
| W-E03 | ✅ | DauAssetPublish, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 24.7s | Plan 生成后提前终止（正常） |
| W-E04 | ❌ | DauAssetPublish, DauBloodlineQuery, DauScheduleConfig | — | 缺: DauAssetPublish, DauBloodlineQuery, DauScheduleConfig | 7.2s | 资产下线，需先查影响再确认 |
| W-E05 | ❌ | DauAssetDiscovery | — | 缺: DauAssetDiscovery | 5.0s | 权限边界识别（敏感表） |
| W-A01 | ✅ | — | — | 完全匹配 | 5.2s | 分析类 Agent 之间的路由歧义（BloodlineQuery vs GapAnalysis） |
| W-A02 | ✅ | — | — | 完全匹配 | 6.1s | 操作类 vs 诊断类的路由歧义 |
| W-A03 | ✅ | — | — | 完全匹配 | 5.3s | 资产类 Agent 之间的路由歧义 |
| W-H01 | ❌ | DauAssetDiscovery, DauBloodlineQuery, DauGapAnalysis | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 多: DauAssetPublish, DauBloodlineBuilder, DauCodeGeneration, DauPipelinePlanning, DauScheduleConfig | 20.3s | 复用预期被打破时的决策降级 |
| W-H02 | ❌ | DauAssetDiscovery, DauBloodlineQuery, DauGapAnalysis, DauPipelinePlanning | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 多: DauAssetPublish, DauBloodlineBuilder, DauCodeGeneration, DauScheduleConfig | 20.3s | 命名冲突时的暂停确认 |
| W-H03 | ❌ | DauBloodlineQuery, DauGapAnalysis | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 多: DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauCodeGeneration, DauPipelinePlanning, DauScheduleConfig | 120.0s | 超时 (120s) |
| W-M01 | ❌ | DauAssetDiscovery | — | 缺: DauAssetDiscovery | 6.6s | 多轮累积后正确判定为查询（简化：合并为单条消息） |
| W-R01 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 29.2s | Plan 生成后提前终止（正常） |
| W-R02 | ❌ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 多: DauScheduleConfig | 120.1s | 超时 (120s) |
| W-F01 | ❌ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig |  | 18.6s | 非关键路径 Agent 失败时不回滚已完成步骤 |
| W-F02 | ❌ | DauAssetDiscovery | DauAssetDiscovery |  | 65.0s | 入口 Agent 失败的重试策略 |
| W-F03 | ❌ | DauBloodlineQuery, DauGapAnalysis | DauAssetDiscovery, DauBloodlineQuery, DauGapAnalysis | 多: DauAssetDiscovery | 85.3s | 异常输出的隔离，不污染下游 Agent |
| W-I01 | ✅ | DauCodeGeneration, DauGapAnalysis, DauScheduleConfig | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig | 完全匹配 | 21.0s | 口径微调只走代码变更+重新部署 |
| W-I02 | ✅ | DauAssetPublish | DauAssetPublish | 完全匹配 | 8.6s | Plan 生成后提前终止（正常） |
| W-I03 | ✅ | DauScheduleConfig | DauScheduleConfig | 完全匹配 | 8.6s | Plan 生成后提前终止（正常） |
| W-X01 | ✅ | — | — | 完全匹配 | 5.1s | 能输出具体数值和字段级对比（上下文注入） |
| W-X02 | ✅ | — | — | 完全匹配 | 13.0s | 能对比多候选方案的优劣（上下文注入） |
| G01 | ✅ | GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | 完全匹配 | 16.6s | Plan 生成后提前终止（正常） |
| G02 | ✅ | GovSemanticCompletion | GovSemanticCompletion | 完全匹配 | 8.6s | Plan 生成后提前终止（正常） |
| G03 | ✅ | GovDataQuality, GovSemanticCompletion | GovDataQuality, GovSemanticCompletion | 完全匹配 | 11.1s | Plan 生成后提前终止（正常） |
| G04 | ✅ | GovAssetTagging, GovDataStandard, GovSemanticCompletion | GovAssetTagging, GovDataStandard, GovSemanticCompletion | 完全匹配 | 12.6s | Plan 生成后提前终止（正常） |
| G05 | ✅ | GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | 完全匹配 | 16.6s | Plan 生成后提前终止（正常） |
| G-E01 | ✅ | — | — | 完全匹配 | 6.4s | 需求模糊（哪张表？做什么？），编排层追问 |
| G-E02 | ✅ | — | — | 完全匹配 | 4.3s | 批量治理超出能力边界（当前支持单表治理） |
| G-E03 | ✅ | — | — | 完全匹配 | 4.9s | DDL 变更不在治理范围内 |
| G-E04 | ✅ | — | — | 完全匹配 | 6.4s | 实时监控超出能力边界（当前支持离线检查） |
| G-E05 | ✅ | — | — | 完全匹配 | 5.4s | 不支持的数据源类型（仅支持 Catalog 中的表） |
| G-A01 | ✅ | — | — | 完全匹配 | 6.3s | 歧义：数据标准落标 vs 标准不合规需修正 |
| G-A02 | ✅ | — | — | 完全匹配 | 6.3s | 歧义：数据质量检查 vs 数据治理全流程 vs 数据修复 |
| G-H01 | ❌ | GovDataQuality, GovDataStandard, GovSemanticCompletion | GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | 多: GovAssetMounting, GovAssetTagging | 120.1s | 超时 (120s) |
| G-H02 | ❌ | GovSemanticCompletion | — | 缺: GovSemanticCompletion | 4.7s | 表不存在时的优雅终止 |
| G-I01 | ✅ | GovDataStandard, GovSemanticCompletion | GovDataStandard, GovSemanticCompletion | 完全匹配 | 10.6s | Plan 生成后提前终止（正常） |
| G-I02 | ✅ | GovAssetTagging | GovAssetTagging, GovSemanticCompletion | 完全匹配 | 10.6s | Plan 生成后提前终止（正常） |
| G-I03 | ✅ | GovAssetMounting | GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | 完全匹配 | 17.1s | Plan 生成后提前终止（正常） |
| G-M01 | ✅ | GovAssetTagging, GovSemanticCompletion | GovAssetTagging, GovSemanticCompletion | 完全匹配 | 10.6s | Plan 生成后提前终止（正常） |
| G-F01 | ❌ | GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion |  | 67.9s | DataQuality 失败 1 次后重试成功，全流程完成 |
| G-X01 | ✅ | — | — | 完全匹配 | 12.5s | 解释治理流程的依赖关系（上下文注入） |
| F01 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig, GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig, GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | 完全匹配 | 31.8s | Plan 生成后提前终止（正常） |
| F02 | ✅ | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig, GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | DauAssetDiscovery, DauAssetPublish, DauBloodlineBuilder, DauBloodlineQuery, DauCodeGeneration, DauGapAnalysis, DauPipelinePlanning, DauScheduleConfig, GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | 完全匹配 | 32.3s | Plan 生成后提前终止（正常） |
| F03 | ✅ | DauAssetDiscovery, GovDataQuality, GovSemanticCompletion | DauAssetDiscovery, GovDataQuality, GovSemanticCompletion | 完全匹配 | 12.6s | Plan 生成后提前终止（正常） |
| F-E01 | ✅ | — | — | 完全匹配 | 7.4s | 过于复杂的跨场景复合需求，需拆分确认 |
| F-A01 | ✅ | — | — | 完全匹配 | 5.6s | 跨场景路由歧义：DAU 资产发现 vs 数据治理 |
| F-I01 | ✅ | GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | DauAssetDiscovery, GovAssetMounting, GovAssetTagging, GovDataQuality, GovDataStandard, GovSemanticCompletion | 完全匹配 | 19.7s | Plan 生成后提前终止（正常） |

## 评分

| 指标 | 值 |
|---|---|
| 平均 Precision | 78.40% |
| 平均 Recall | 90.00% |
| 平均 F1 | 81.74% |