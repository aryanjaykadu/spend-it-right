"""The research model can only learn from mature outcomes from the same creator."""
import numpy as np
from scripts.early_residuals import history


def test_error_history_is_lagged_and_creator_specific():
    day = np.array([14, 13, 7, 8, 14, 7])
    ids = np.array([1, 1, 1, 1, 2, 2])
    residuals = np.array([0., 0., -1., 1., 0., 2.])
    a = history(ids, day, residuals)
    np.testing.assert_allclose(a[0], [-.2, .2, 1])
    np.testing.assert_allclose(a[4], [.4, .4, 1])
    np.testing.assert_array_equal(a[[1, 2, 3, 5]], 0)
    residuals[day > 7] = 1e6
    np.testing.assert_array_equal(a, history(ids, day, residuals))


def test_error_history_uses_at_most_ten_mature_results():
    day = np.arange(25)
    residuals = np.ones(25)
    residuals[:8] = -1
    np.testing.assert_allclose(history(np.ones_like(day), day, residuals)[-1],
                               [10/14, 10/14, 10])
