"""shap 返回形状的折叠逻辑：列表、三维与二维都要折成（样本数，特征数）。"""

import numpy as np

from packages.prediction.service import fold_shap


def test_list_of_two_classes_uses_positive_class():
    class_zero = np.zeros((2, 3))
    class_one = np.ones((2, 3))
    folded = fold_shap([class_zero, class_one])
    assert folded.shape == (2, 3)
    assert np.all(folded == 1.0)


def test_three_dimensional_array_uses_last_class():
    values = np.zeros((2, 3, 2))
    values[..., 1] = 7.0
    folded = fold_shap(values)
    assert folded.shape == (2, 3)
    assert np.all(folded == 7.0)


def test_two_dimensional_array_is_unchanged():
    values = np.arange(6, dtype=float).reshape(2, 3)
    folded = fold_shap(values)
    assert np.array_equal(folded, values)
