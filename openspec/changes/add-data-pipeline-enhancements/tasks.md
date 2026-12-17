# Tasks: 数据链路与模型评估增强

## 1. 训练内清洗与特征选择

- [x] 1.1 cleaning/selector 契约校验与默认值（policy.cleaning_valid/selector_valid），
  非法载荷稳定报错；内核契约测试覆盖边界（percentile 0/50、k 越界、未知算法、多余键）
- [x] 1.2 apply_cleaning 实现：按身份去重保留首条、缺失行丢弃、离群截断界只在训练
  分区拟合，逐分区计数进报告；内核测试验证计数与截断界
- [x] 1.3 feature_selection 模块实现 correlation / selectkbest_f / selectkbest_mi /
  rfe，只在训练矩阵拟合，剔除原因（共线性/排名）与分数进报告；内核测试验证
  共线剔除与各算法保留 k 个
- [x] 1.4 预处理默认全部标准化（v5），逐特征覆盖保留；旧默认断言按新口径更新
- [x] 1.5 训练报告扩展 cleaning / selection / importance / distribution /
  level_definition / tree（RF export_text 深度 4）
- [x] 1.6 应用级训练端到端：真实数据集上各 selector 算法训练成功、报告字段齐备、
  特征合同与预测链路一致（真实 MySQL 验证）
  - 证据（2026-12-17）：应用级套件真实 MySQL 全量通过——integration 158 passed
    （45:23）+ application 37 passed（2:38），含 root_request 白名单修复（631b2de）
    后的训练/注册全链路；清洗与选择器契约由内核用例覆盖。

## 2. 总和二维数据集与分布

- [x] 2.1 DatasetService.export_all：全部分区合为一张 CSV（split 列 + CSV_FIELDS），
  工件校验与资源预算一致；API partition=all
- [x] 2.2 DatasetService.distribution：按冻结分区文件计算类别计数/每特征均值标准差/
  起止事件；API GET /datasets/{id}/distribution
- [ ] 2.3 前端 DatasetPage：分布展示、总和二维表导出按钮（浏览器实测下载内容与
  split 列正确）

## 3. 模型编号、模型库与独立评估

- [x] 3.1 ModelRun display_number（{plugin}-{seq:03d} 按插件递增），列表与详情返回
- [x] 3.2 GET /model-runs/{id}/evaluation：曲线（ROC/PR 由 probabilities.csv 重算、
  降采样）、阈值定义、重要性、分布、树文本；与预测接口分离
- [x] 3.3 GET /model-runs/{id}/consistency：两模型交叉判定矩阵、一致率、Cohen's κ、
  高风险精确率与保守选择策略说明（无 LLM 通道口径）
- [ ] 3.4 前端 ModelsPage：编号展示与模型库分组；新增 EvaluatePage：模型选择、
  指标对比表、ROC/PR 曲线、特征重要性条形图、RF 树状图、一致性面板
- [ ] 3.5 前端 ReviewPage：等级旁「?」悬停显示高中低判定定义（阈值来源/数值）；
  批量预测入口（发起/队列/结果/导出）

## 4. 文档与回归

- [x] 4.1 docs/03/04/05/07/08 同步（训练请求契约、新接口、验收计划、追踪矩阵）
  - 证据（2026-12-16/17）：docs/03/04/07/08 第三十二阶段章节 + 非功能测试记录/
    缺陷处置记录/系统测试计划与用例文档/change 校验汇总入库（11e279c 等）
- [x] 4.2 全量内核套件回归 + 应用级用例回归 + 浏览器实测记录
  - 证据（2026-12-16/17）：内核 608 passed（40.9s）、前端 74/74、应用级
    integration 158 passed（45:23）+ application 37 passed（2:38）；
    浏览器实测（Playwright 真实 Chromium）feedback-batch 4/4 通过，全套结果
    见 runtime/acceptance/browser.xml
- [x] 4.3 Sprint 3 阶段报告与汇报材料（含反馈 14 条逐条处置对照）
  - 证据：docs/reports/2026-12-16-第三十二阶段Sprint3反馈批报告.md、
    docs/reports/2026-12-17-范围内Change校验汇总.md、桌面 Sprint3 汇报稿
