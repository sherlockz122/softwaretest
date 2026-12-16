# Change: 数据链路与模型评估增强（Sprint 3 反馈批）

## Why

Sprint 3 评审反馈 14 条，其中数据链路与模型评估相关 9 条：

1. 训练/验证/测试完整合一，输出一个总和二维数据集并可导出 CSV；
2. 复训练要考虑分布情况；
3. 数据预处理不用逐个特征选，一般全部标准化；
4. 特征选择用相关性分析/特征工程（可选算法），不按主观意识手工挑；
5. 加数据清洗环节；
6. 历史模型区分开，编号有意义；
7. 加已训练的模型库；
8. 主要影响因素的计算与排序方法要明确；
12. 批量预测后加评估环节，与预测分开（比较模型效果时评判）；
13. 阈值选择口径（超过多少判缺陷）要显式；
14. 提供树状图、曲线。

## What Changes

- 训练请求新增 `cleaning`（去重/缺失行丢弃/离群截断，界只在训练分区拟合）与
  `selector`（correlation / selectkbest_f / selectkbest_mi / rfe，只在训练分区拟合），
  全部落入报告与幂等请求；预处理默认全部标准化（v5，逐特征覆盖保留为高级选项）。
- 数据集详情新增 `GET /datasets/{id}/distribution`（各分区类别计数、每特征均值/
  标准差、起止事件）；`GET /datasets/{id}?format=csv&partition=all` 导出总和二维
  数据集（全部分区 + split 列）。
- 模型运行新增 `display_number`（`{plugin}-{seq:03d}` 按插件递增）；详情与列表
  展示模型库口径；新增 `GET /model-runs/{id}/evaluation`（曲线/重要性/阈值定义/
  树文本/分布，由工件重算）与 `GET /model-runs/{id}/consistency?other=`（多模型
  结论交叉判定与保守选择策略说明）。
- 训练报告新增 `cleaning`、`selection`、`importance`（LR 标准化系数 / RF MDI）、
  `distribution`、`level_definition`（高中低判定定义与阈值来源）、RF 首树文本
  （export_text，深度 4，供树状图渲染）。

## Capabilities

### New Capabilities

- `data-cleaning-and-selection`：训练内清洗与特征选择契约，拟合范围限于训练分区。
- `dataset-combined-export`：总和二维数据集 CSV 导出与分区分布查询。
- `model-evaluation-panel`：独立评估接口（曲线/重要性/树/阈值定义）与多模型一致性。

### Modified Capabilities

- `training-pipeline`：默认全标准化（v5）；报告结构扩展。
- `model-library`：display_number 编号与模型库列表。

## Impact

- **后端**：packages/modeling/{policy,train,feature_selection(新),service}.py、
  packages/mining/dataset_service.py、apps/api/{models,datasets}.py。
- **前端**：DatasetPage（默认全标准化一键、特征选择、清洗、导出、分布）、
  ModelsPage（编号与模型库、评估页入口）、新增 EvaluatePage（指标对比/曲线/树/
  一致性）。
- **数据库**：无新迁移（display_number 由查询计算）。
- **口径红线不变**：评估与曲线均基于训练产出的工件重算，不引入新标签；候选发布
  仍未接入，评估仅用于模型间比较。

## Validation

- 内核契约测试（contracts/清洗/选择/重要性/分布）+ 全量内核套件回归。
- 应用级：训练任务端到端跑通 cleaning/selector 各算法并核对报告字段。
- 前端组件测试 + 浏览器实测（独立新卷）。
