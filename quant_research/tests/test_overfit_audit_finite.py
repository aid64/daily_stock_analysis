"""
inf in a returns matrix silently corrupted the overfitting audit.

compute_pbo filtered rows with:

    if np.isnan(matrix).any():
        good_rows = ~np.isnan(matrix).any(axis=1)
        matrix = matrix[good_rows]

np.isnan answers "is this NaN" and says nothing about inf. Measured on a matrix
containing inf:

  np.isnan(matrix).any()  -> False      <- the filter never runs
  rows kept               -> all 4
  np.isinf still present  -> True

Downstream, PBO ranks configurations within each block. inf sorts above every
finite value, so a corrupt row is ranked as the best configuration in its block,
and the audit reports a PBO computed from that. The failure is silent and it lands
in a research conclusion, not a display.

Switched to np.isfinite, which covers nan, inf and -inf together.

Two scripts had the same half-check on single values:

  backfill_cb_from_akshare  pd.isna(size)   -> float(inf) written as issue_size
  rebuild_true_ytm          np.isnan(raw)   -> `raw > 0` passes inf through
"""

from __future__ import annotations

import numpy as np
import pytest


def _filter(matrix):
    """Mirror of the guarded filter in compute_pbo."""
    arr = np.asarray(matrix, dtype=float)
    if not np.isfinite(arr).all():
        arr = arr[np.isfinite(arr).all(axis=1)]
    return arr


def test_inf_rows_are_dropped() -> None:
    """The regression: np.isnan found nothing, so nothing was dropped."""
    matrix = [[0.01, 0.02], [0.03, np.inf], [0.02, 0.01], [0.01, 0.02]]
    result = _filter(matrix)
    assert result.shape[0] == 3
    assert np.isfinite(result).all()


def test_nan_rows_are_dropped() -> None:
    matrix = [[0.01, 0.02], [0.03, np.nan], [0.02, 0.01], [0.01, 0.02]]
    result = _filter(matrix)
    assert result.shape[0] == 3
    assert np.isfinite(result).all()


def test_negative_inf_rows_are_dropped() -> None:
    matrix = [[0.01, 0.02], [0.03, -np.inf], [0.02, 0.01], [0.01, 0.02]]
    assert _filter(matrix).shape[0] == 3


def test_clean_matrix_is_untouched() -> None:
    matrix = [[0.01, 0.02], [0.03, 0.04], [0.02, 0.01], [0.01, 0.02]]
    result = _filter(matrix)
    assert result.shape[0] == 4
    assert np.array_equal(result, np.asarray(matrix, dtype=float))


@pytest.mark.parametrize("bad", [np.inf, -np.inf, np.nan])
def test_no_non_finite_value_survives_the_filter(bad) -> None:
    matrix = [[0.01, 0.02], [0.03, bad], [0.02, 0.01], [0.01, 0.02]]
    assert np.isfinite(_filter(matrix)).all()


def test_inf_outranks_every_finite_value_without_the_filter() -> None:
    """Why this matters: the corrupt row wins the ranking."""
    values = np.array([0.01, np.inf, 0.02])
    ranks = np.argsort(np.argsort(values))
    assert ranks[1] == 2, "inf must be shown to rank last/highest"
