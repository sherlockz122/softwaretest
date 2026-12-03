# Change: fix-rf-shap-explanation

## Why

用随机森林做候选预测时，页面一直拿不到结果。联调时临时打开 worker 的异常堆栈才看到两条真实的失败：先是虚拟环境里没有 `shap`，装上之后又在 `packages/prediction/service.py:482` 报 `TypeError: only 0-dimensional arrays can be converted to Python scalars`。

第二条是代码与新版本 shap 的接口不一致：`shap==0.47.2` 的 `TreeExplainer.shap_values()` 返回形状为 `(样本数, 特征数, 类别数)` 的三维数组，而代码按旧版「二元返回列表、取第二项」的约定写，于是在解释阶段逐个元素取到的是数组而不是标量。

## What Changes

- 解释分支兼容两种返回形状：列表取正类那一项，三维数组取最后一维的正类；一维与二维保持原样。
- 不改变概率、阈值与因素的语义，也不改接口返回结构。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

`candidate-prediction`：随机森林的解释在 `shap` 0.47 下也能产出逐特征贡献，不再因为返回形状变化而整单失败。

## Impact

- 受影响代码：`packages/prediction/service.py` 的 `_explain`。
- 受影响文档：本记录与 `docs/reports/2026-12-03-前后端联调记录.md` 的第 4 节。
- 关联用户故事：US-16（候选预测）与 US-17（风险评审）。
- 非目标：不改 SHAP 的采样与解释口径，不为缺失特征引入新的补齐策略，也不把 `shap` 变成一个可选依赖。
