"""数据清洗 / 特征选择 / 默认全标准化 / 影响因素与分布口径的内核契约（Sprint 3 反馈批）。"""

# === AI 辅助说明 ===
# 本文件共 12 条测试用例（def 级，不含参数化展开）
# [AI生成-人工修改]：12 条（AI 生成初稿与断言，经人工审核修正后采纳）
# [手写]：0 条
# 使用工具：Claude Code（Claude 系列大模型）
# 提示词见：prompts/unit_kernel_01.md（单元类归档）

import numpy as np
import pytest

from packages.mining.public_dataset import NUMERIC_FIELDS
from packages.modeling import feature_selection, policy
from packages.modeling.train import apply_cleaning, feature_importance, distribution_of


# ---------- 预处理默认：不再按插件分叉，未给出的特征一律标准化 ----------


@pytest.mark.parametrize("plugin", ["lr", "rf"])
def test_default_forms_are_all_standardize(plugin):
    plan = policy.feature_plan(plugin, None, None)
    assert set(plan["forms"].values()) == {"standardize"}
    assert plan["forms"]["la"] == "standardize"


def test_explicit_forms_still_override():
    plan = policy.feature_plan("rf", ["la", "ld"], {"ld": "raw"})
    assert plan["forms"] == {"la": "standardize", "ld": "raw"}


# ---------- 清洗契约 ----------


@pytest.mark.parametrize(
    "value",
    [
        {"deduplicate": 1},
        {"missing_policy": "fill"},
        {"outlier_percentile": 0},
        {"outlier_percentile": 50},
        {"outlier_percentile": "5"},
        {"unknown_key": True},
        [],
    ],
)
def test_cleaning_contract_rejects(value):
    with pytest.raises(policy.ModelError, match="MODEL_CLEANING_INVALID"):
        policy.cleaning_valid(value)


def test_cleaning_default_and_normalization():
    assert policy.cleaning_valid(None) == {
        "deduplicate": True,
        "missing_policy": "drop",
        "outlier_percentile": None,
    }
    assert policy.cleaning_valid({"outlier_percentile": 2.5})["outlier_percentile"] == 2.5


def test_cleaning_dedup_keeps_first_and_counts():
    rng = np.random.default_rng(3)
    x = rng.uniform(1, 50, size=(8, 12))
    parts = {
        "train": {
            "x": x[:6].copy(),
            "y": np.array([0, 1, 0, 1, 0, 1]),
            "events": np.arange(6),
            "identities": np.array(["a", "b", "a", "c", "b", "d"]),
            "rows": [dict(zip(NUMERIC_FIELDS, x[i])) for i in range(6)],
        }
    }
    parts["train"]["effort"] = parts["train"]["x"][:, 0] + parts["train"]["x"][:, 1]
    report = apply_cleaning(parts, policy.cleaning_valid(None))
    assert report["rows_before"]["train"] == 6 and report["rows_after"]["train"] == 4
    assert report["dropped"]["train"]["deduplicated"] == 2
    assert parts["train"]["identities"].tolist() == ["a", "b", "c", "d"]
    assert len(parts["train"]["rows"]) == 4


def test_cleaning_outlier_clip_fitted_on_train_only():
    rng = np.random.default_rng(5)
    parts = {
        "train": {
            "x": np.array([[1.0, 1000.0], [2.0, 2.0], [3.0, 3.0], [4.0, 4.0]]),
            "y": np.array([0, 1, 0, 1]),
            "events": np.arange(4),
            "identities": np.array(["a", "b", "c", "d"]),
            "rows": [{}] * 4,
        },
        "test": {
            "x": np.array([[5.0, 5000.0], [6.0, 6.0]]),
            "y": np.array([1, 0]),
            "events": np.arange(2),
            "identities": np.array(["e", "f"]),
            "rows": [{}] * 2,
        },
    }
    for d in parts.values():
        d["effort"] = d["x"][:, 0] + d["x"][:, 1]
    report = apply_cleaning(
        parts, policy.cleaning_valid({"outlier_percentile": 25})
    )
    assert report["outlier_bounds"] == {"lower": [1.75, 2.75], "upper": [3.25, 253.0]}
    # 训练分区的 1000 被截断到界内，测试分区同界应用
    assert parts["train"]["x"][0, 1] == 253.0
    assert parts["test"]["x"][0, 1] == 253.0


# ---------- 特征选择契约与算法 ----------


@pytest.mark.parametrize(
    "value",
    [
        {"algorithm": "pca"},
        {"algorithm": "correlation", "k": 1},
        {"algorithm": "correlation", "k": 13},
        {"algorithm": "selectkbest_f"},
        {"algorithm": "rfe", "correlation_threshold": 0.9},
        {"algorithm": "correlation", "k": 4, "correlation_threshold": 0},
    ],
)
def test_selector_contract_rejects(value):
    with pytest.raises(policy.ModelError, match="MODEL_SELECTOR_INVALID"):
        policy.selector_valid(value)


def test_selector_none_keeps_all():
    kept, report = feature_selection.select(
        policy.selector_valid(None),
        np.zeros((4, 4)),
        np.array([0, 1, 0, 1]),
        ["a", "b", "c", "d"],
    )
    assert kept == ["a", "b", "c", "d"] and report["algorithm"] == "none"


def test_correlation_selector_drops_collinear_and_ranks():
    rng = np.random.default_rng(7)
    base = rng.uniform(0, 1, 200)
    x = np.column_stack([base, base + rng.normal(0, 1e-3, 200), rng.uniform(0, 1, 200)])
    y = (base > 0.5).astype(int)
    kept, report = feature_selection.select(
        policy.selector_valid({"algorithm": "correlation", "k": 3}),
        x,
        y,
        ["signal", "collinear", "noise"],
    )
    assert kept == ["signal", "noise"]
    assert report["removed"]["collinear"].startswith("collinear_with_signal")
    assert report["scores"]["signal"] > report["scores"]["noise"]


def test_selectkbest_and_rfe_keep_k():
    rng = np.random.default_rng(11)
    x = rng.uniform(-1, 1, (120, 6))
    y = (x[:, 0] * 3 + x[:, 1] - 0.5 > 0).astype(int)
    names = list("abcdef")
    for algorithm in ("selectkbest_f", "selectkbest_mi", "rfe"):
        kept, report = feature_selection.select(
            policy.selector_valid({"algorithm": algorithm, "k": 3}), x, y, names
        )
        assert len(kept) == 3 and kept == [n for n in names if n in kept]
        assert report["kept"] == kept and len(report["removed"]) == 3


# ---------- 影响因素与分布口径 ----------


def test_feature_importance_lr_and_rf_methods():
    class FakeLR:
        coef_ = np.array([[0.5, -2.0, 0.1]])

    class FakeRF:
        feature_importances_ = np.array([0.7, 0.2, 0.1])

    lr = feature_importance(FakeLR(), ["a", "b", "c"])
    assert lr["method"] == "standardized_logistic_coefficient"
    assert lr["ranked"] == ["b", "a", "c"] and lr["values"]["b"] == -2.0
    rf = feature_importance(FakeRF(), ["a", "b", "c"])
    assert rf["method"] == "mean_decrease_impurity" and rf["ranked"] == ["a", "b", "c"]
    assert "因果" in lr["disclaimer"]


def test_distribution_counts_and_stats():
    parts = {
        "train": {
            "x": np.array([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0], [7.0, 8.0]]),
            "y": np.array([0, 0, 1, 1]),
            "events": np.array([10, 11, 12, 13]),
        },
        "test": {
            "x": np.array([[0.0, 0.0]]),
            "y": np.array([0]),
            "events": np.array([20]),
        },
    }
    result = distribution_of(parts, ["a", "b"])
    assert result["train"]["classes"] == {"clean": 2, "buggy": 2}
    assert result["train"]["feature_stats"]["a"] == {"mean": 4.0, "std": pytest.approx(2.2360679775)}
    assert result["test"]["first_event"] == 20 and result["test"]["last_event"] == 20
