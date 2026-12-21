"""Tests for imu_analysis.preprocessing.interpolate_saturated.

The reference values are shared with the R tests
(analysis/R/tests/testthat/test-interpolate_saturated.R), so that both
implementations give the same results.

Run from `analysis/python`:  uv run pytest
"""

import numpy as np
import pandas as pd
import pytest

from imu_analysis.preprocessing import interpolate_saturated

# Signals clipped at +-1000, as a gyroscope set to +-1000 deg/s: only the first
# column saturates.
T = np.arange(1000)
TRUE = np.column_stack([
    1200 * np.sin(2 * np.pi * T / 200),
    800 * np.cos(2 * np.pi * T / 150),
    300 * np.sin(2 * np.pi * T / 90),
])
CLIPPED = np.clip(TRUE, -1000, 1000)

# Interpolated values of the first column (natural cubic spline), also checked in R
REFERENCE = {50: 1193.4357205058636, 52: 1191.2092492440754, 150: -1193.4357205058643, 151: -1192.879102690417}


def test_matches_reference_values():
    out = interpolate_saturated(CLIPPED, threshold=999)
    for i, value in REFERENCE.items():
        assert out[i, 0] == pytest.approx(value, rel=0, abs=1e-9)


def test_only_saturated_samples_change():
    out = interpolate_saturated(CLIPPED, threshold=999)
    saturated = np.abs(CLIPPED) > 999
    assert saturated[:, 0].sum() > 0 and not saturated[:, 1:].any()
    np.testing.assert_array_equal(out[~saturated], CLIPPED[~saturated])


def test_recovers_the_clipped_signal():
    out = interpolate_saturated(CLIPPED, threshold=999)
    saturated = np.abs(CLIPPED) > 999
    # clipping is up to 200 off; the spline recovers the peaks within a few units
    assert np.abs(CLIPPED[saturated] - TRUE[saturated]).max() == pytest.approx(200, abs=1)
    assert np.abs(out[saturated] - TRUE[saturated]).max() < 10


def test_input_is_not_modified():
    X = CLIPPED.copy()
    interpolate_saturated(X, threshold=999)
    np.testing.assert_array_equal(X, CLIPPED)


def test_keeps_pandas_types_index_and_columns():
    df = pd.DataFrame(CLIPPED, columns=["gx", "gy", "gz"], index=T + 5000)
    out = interpolate_saturated(df, threshold=999)
    assert isinstance(out, pd.DataFrame)
    assert list(out.columns) == ["gx", "gy", "gz"]
    assert out.index.equals(df.index)
    np.testing.assert_array_equal(out.to_numpy(), interpolate_saturated(CLIPPED, threshold=999))

    s = interpolate_saturated(df["gx"], threshold=999)
    assert isinstance(s, pd.Series) and s.name == "gx" and s.index.equals(df.index)


def test_one_dimensional_input():
    out = interpolate_saturated(CLIPPED[:, 0], threshold=999)
    assert out.shape == (1000,)
    np.testing.assert_array_equal(out, interpolate_saturated(CLIPPED, threshold=999)[:, 0])


def test_no_saturation_returns_an_identical_copy():
    out = interpolate_saturated(CLIPPED[:, 1:], threshold=999)
    np.testing.assert_array_equal(out, CLIPPED[:, 1:])


@pytest.mark.parametrize(
    ("X", "threshold", "message"),
    [
        (np.r_[2000.0, 0.0, 1.0, 2.0], 999, "first and last"),
        (np.r_[0.0, 1.0, 2.0, 2000.0], 999, "first and last"),
        (np.r_[0.0, np.nan, 2.0], 999, "NaN"),
        (np.r_[0.0, 1.0, 2.0], 0, "threshold"),
        (np.r_[0.0, 1.0, 2.0], np.inf, "threshold"),
    ],
)
def test_rejects_invalid_input(X, threshold, message):
    with pytest.raises(ValueError, match=message):
        interpolate_saturated(X, threshold=threshold)
