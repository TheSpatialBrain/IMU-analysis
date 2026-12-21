"""Tests for imu_analysis.preprocessing.interpolate_saturated.

The reference values are shared with the R tests
(analysis/R/tests/testthat/test-interpolate_saturated.R), so that both
implementations give the same results.

Run from `analysis/python`:  uv run pytest
"""

import numpy as np
import pandas as pd
import pytest

from imu_analysis.preprocessing import interpolate_saturated, subtract_offsets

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


# subtract_offsets ----

# Shared with the R tests (analysis/R/tests/testthat/test-subtract_offsets.R)
SMALL = pd.DataFrame({
    "time": [0.0, 0.1, 0.2],
    "ax": [0.10, 0.50, -1.00], "ay": [0.00, 0.20, 0.30], "az": [1.00, 0.90, 0.10],
    "gx": [1.0, 2.0, 3.0], "gy": [0.0, -1.0, 4.0], "gz": [10.0, 10.0, 10.0],
    "temp": [25.0, 25.0, 25.0],
})
OFFSETS = pd.DataFrame(
    {"offset.x": [0.1, 1.0], "offset.y": [-0.2, 2.0], "offset.z": [0.05, 3.0],
     "stretch.x": [1.1, np.nan], "stretch.y": [0.9, np.nan], "stretch.z": [1.0, np.nan]},
    index=["acc", "gyr"],
)
EXPECTED_ACC = np.array([[0.0, 0.18, 0.95], [0.44, 0.36, 0.85], [-1.21, 0.45, 0.05]])
EXPECTED_GYR = np.array([[0.0, -2.0, 7.0], [1.0, -3.0, 7.0], [2.0, 2.0, 7.0]])


def test_subtract_offsets_with_stretch():
    out = subtract_offsets(SMALL, OFFSETS)
    np.testing.assert_allclose(out[["ax", "ay", "az"]].to_numpy(), EXPECTED_ACC, rtol=0, atol=1e-12)
    np.testing.assert_allclose(out[["gx", "gy", "gz"]].to_numpy(), EXPECTED_GYR, rtol=0, atol=1e-12)


def test_subtract_offsets_without_stretch():
    out = subtract_offsets(SMALL, OFFSETS[["offset.x", "offset.y", "offset.z"]])
    expected = SMALL[["ax", "ay", "az"]].to_numpy() - np.array([0.1, -0.2, 0.05])
    np.testing.assert_allclose(out[["ax", "ay", "az"]].to_numpy(), expected, rtol=0, atol=1e-12)


def test_subtract_offsets_keeps_other_columns_and_input():
    data = SMALL.copy()
    out = subtract_offsets(data, OFFSETS)
    assert list(out.columns) == list(SMALL.columns) and out.index.equals(SMALL.index)
    pd.testing.assert_series_equal(out["time"], SMALL["time"])
    pd.testing.assert_series_equal(out["temp"], SMALL["temp"])
    pd.testing.assert_frame_equal(data, SMALL)


def test_subtract_offsets_rejects_invalid_offsets():
    with pytest.raises(ValueError, match="rows 'acc' and 'gyr'"):
        subtract_offsets(SMALL, OFFSETS.loc[["acc"]])
    with pytest.raises(ValueError, match="stretch"):
        subtract_offsets(SMALL, OFFSETS.drop(columns="stretch.z"))
    bad = OFFSETS.copy()
    bad.loc["acc", "stretch.x"] = np.nan
    with pytest.raises(ValueError, match="stretch factors"):
        subtract_offsets(SMALL, bad)
    with pytest.raises(ValueError, match="no column"):
        subtract_offsets(SMALL.drop(columns="gz"), OFFSETS)


def test_load_imu_subtracts_offsets_before_remapping():
    import io
    import math
    import warnings
    from contextlib import redirect_stdout
    from pathlib import Path

    from imu_analysis.io import apply_invmatrix, load_imu, rotate_V_CCW_about_z

    fname = Path(__file__).resolve().parents[3] / "data" / "calibration_data.txt"
    if not fname.is_file():
        pytest.skip(f"{fname} not found")
    with redirect_stdout(io.StringIO()), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        raw = load_imu(fname, remap=False, verbose=False)
        unmapped = load_imu(fname, remap=False, verbose=False, offsets=OFFSETS)
        mapped = load_imu(fname, remap=True, verbose=False, offsets=OFFSETS)

    expected = subtract_offsets(raw, OFFSETS)
    pd.testing.assert_frame_equal(unmapped, expected)
    invmat = np.diag([1.0, -1.0, -1.0])
    for cols in (["ax", "ay", "az"], ["gx", "gy", "gz"]):
        expected[cols] = apply_invmatrix(rotate_V_CCW_about_z(expected[cols], math.pi / 4), invmat)
    pd.testing.assert_frame_equal(mapped, expected)
