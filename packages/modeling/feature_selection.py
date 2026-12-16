"""特征选择：只在训练分区拟合，选出的特征子集进入模型特征合同。

反馈口径（Sprint 3）：特征选择用相关性分析/特征工程，提供可选算法，
不按主观意识手工挑；拟合统计（分数/阈值/剔除原因）全部进训练报告。

算法：
- correlation：按与标签的 |点双列相关| 排序取 top-k；再按共线性阈值
  （成对 |相关| > threshold）剔除排序靠后的冗余特征，剔除原因记录在案。
- selectkbest_f / selectkbest_mi：scikit-learn SelectKBest（ANOVA F /
  互信息），k 由请求给出。
- rfe：以固定核（LogisticRegression C=1）做递归特征消除取 k 个。
"""

import numpy as np
from sklearn.feature_selection import SelectKBest, f_classif, mutual_info_classif, RFE
from sklearn.linear_model import LogisticRegression

from packages.modeling.policy import ModelError

DISCLAIMER = "特征选择是统计筛选而非因果证明；被剔除的特征不进入模型合同。"


def _point_biserial(x, y):
    """点双列相关（Pearson 对二值标签的特例）；常数列返回 0。"""
    sd = x.std(ddof=0)
    if sd == 0 or len(np.unique(y)) < 2:
        return 0.0
    return float(np.corrcoef(x, y)[0, 1])


def select(spec, train_x, train_y, names):
    """按契约 spec 在训练矩阵上拟合选择器。

    返回 (kept_names, report)：kept_names 顺序固定为原特征顺序；
    report 含算法、参数、每个特征的分数与剔除原因，供报告落档。
    """
    if spec is None or spec.get("algorithm") == "none":
        return list(names), {
            "algorithm": "none",
            "reason": "user_requested_no_selection",
            "kept": list(names),
        }
    algorithm, k = spec["algorithm"], spec["k"]
    x = np.asarray(train_x, dtype=float)
    y = np.asarray(train_y)
    if x.shape[1] != len(names) or not np.isfinite(x).all():
        raise ModelError("MODEL_SELECTOR_INPUT_INVALID")
    scores = {}
    removed = {}
    if algorithm == "correlation":
        threshold = spec["correlation_threshold"]
        order = sorted(
            names, key=lambda n: abs(_point_biserial(x[:, names.index(n)], y)), reverse=True
        )
        kept = []
        for name in order:
            if len(kept) >= k:
                removed[name] = f"rank_beyond_top_{k}"
                continue
            collinear = next(
                (
                    other
                    for other in kept
                    if abs(float(np.corrcoef(x[:, names.index(name)], x[:, names.index(other)])[0, 1]))
                    > threshold
                ),
                None,
            )
            if collinear is not None:
                removed[name] = f"collinear_with_{collinear}_above_{threshold}"
            else:
                kept.append(name)
        scores = {
            name: abs(_point_biserial(x[:, names.index(name)], y)) for name in names
        }
        report = {
            "algorithm": algorithm,
            "k": k,
            "correlation_threshold": threshold,
            "metric": "abs_point_biserial_correlation_with_label",
            "scores": {n: float(scores[n]) for n in names},
            "removed": removed,
            "kept": kept,
        }
    elif algorithm in ("selectkbest_f", "selectkbest_mi"):
        score_func = f_classif if algorithm == "selectkbest_f" else mutual_info_classif
        kwargs = {"random_state": 0} if algorithm == "selectkbest_mi" else {}
        selector = SelectKBest(score_func=score_func, k=k)
        selector.fit(x, y)
        mask = selector.get_support(indices=True)
        kept = [names[i] for i in mask]
        scores = {names[i]: float(selector.scores_[i]) for i in range(len(names))}
        for name in names:
            if name not in kept:
                removed[name] = f"rank_beyond_top_{k}"
        report = {
            "algorithm": algorithm,
            "k": k,
            "metric": "anova_f" if algorithm == "selectkbest_f" else "mutual_information",
            "scores": scores,
            "removed": removed,
            "kept": kept,
        }
    elif algorithm == "rfe":
        core = LogisticRegression(C=1.0, max_iter=1000)
        selector = RFE(estimator=core, n_features_to_select=k)
        selector.fit(x, y)
        mask = selector.get_support(indices=True)
        kept = [names[i] for i in mask]
        ranking = [int(v) for v in selector.ranking_]
        report = {
            "algorithm": algorithm,
            "k": k,
            "core": "logistic_regression_c1",
            "ranking": {name: ranking[i] for i, name in enumerate(names)},
            "scores": {name: float(1.0 / ranking[i]) for i, name in enumerate(names)},
            "removed": {
                name: f"rfe_rank_{ranking[i]}" for i, name in enumerate(names) if name not in kept
            },
            "kept": kept,
        }
    else:
        raise ModelError("MODEL_SELECTOR_INVALID")
    if not kept or len(kept) > len(names):
        raise ModelError("MODEL_SELECTOR_INVALID")
    report["disclaimer"] = DISCLAIMER
    return kept, report
