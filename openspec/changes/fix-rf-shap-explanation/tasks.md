## 1. 解释层形状兼容

- [x] 1.1 改 `packages/prediction/service.py` 的 `_explain`，把 shap 返回值统一折成（样本数，特征数）；做完的判据是随机森林预测任务 succeeded 且因素里的贡献为标量。
  - 验证步骤：对 `d1f859c3` 与候选 `c2424891` 发一次 `POST /predictions/candidate`，任务状态为 succeeded，`prediction_result` 多一行（概率 0.980537）。
- [x] 1.2 用一份合成矩阵分别喂列表、三维与二维三种形状，断言折出的形状一致；做完的判据是三种形状都折成同一形状。
  - 验证步骤：`pytest tests/test_prediction_explain.py` 通过。

## 2. 文档

- [x] 2.1 把联调记录第 4 节从「缺依赖」改成「缺依赖 + 形状不兼容，均已修」；做完的判据是记录里两条根因都写明并给出修复位置。
  - 验证步骤：读记录第 4 节，确认两条根因、修复与复测结论齐备。
