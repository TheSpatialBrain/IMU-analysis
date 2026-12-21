"""Tests for the attitude estimation in load_imu() (apply_filter, filter_type).

Same cases as the R tests (analysis/R/tests/testthat/test-load_imu_filter.R).
"""

import io
import warnings
from contextlib import redirect_stdout
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pytest

from imu_analysis import ekf, madgwick, mahony, plot_imu
from imu_analysis.io import FILTER_SETTINGS, load_imu

FNAME = Path(__file__).resolve().parents[3] / "data" / "calibration_data.txt"
pytestmark = pytest.mark.skipif(not FNAME.is_file(), reason=f"{FNAME} not found")
QUAT = ["qw", "qx", "qy", "qz"]


def _load(**kwargs):
    """load_imu() without its printed diagnostics and its frame-loss warning."""
    with redirect_stdout(io.StringIO()), warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Gaps detected")
        return load_imu(FNAME, verbose=False, **kwargs)


@pytest.fixture(scope="module")
def raw():
    return _load()


def test_no_filter_by_default(raw):
    assert not set(QUAT) & set(raw.columns)


@pytest.mark.parametrize(("filter_type", "func"), [("ekf", ekf), ("madgwick", madgwick), ("mahony", mahony)])
def test_filter_matches_running_it(raw, filter_type, func):
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Attitude estimated")
        d = _load(apply_filter=True, filter_type=filter_type)
    assert list(d.columns) == [*raw.columns, *QUAT]
    expected = func(
        np.radians(raw[["gx", "gy", "gz"]].to_numpy()),
        raw[["ax", "ay", "az"]].to_numpy(),
        frequency=300.0,
        **FILTER_SETTINGS[filter_type],
    )
    np.testing.assert_array_equal(d[QUAT].to_numpy(), expected)
    # directly usable by plot_imu(): 3 panels
    fig, axes = plot_imu(d, tlim=(0, 10), show=False)
    assert len(axes) == 3
    plt.close(fig)


@pytest.mark.filterwarnings("ignore:Gaps detected")
def test_warns_without_offsets_except_mahony():
    with (
        redirect_stdout(io.StringIO()),
        pytest.warns(UserWarning, match="Attitude estimated without subtracting"),
    ):
        load_imu(FNAME, verbose=False, apply_filter=True, filter_type="ekf")
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Gaps detected")
        warnings.filterwarnings("error", message="Attitude estimated")
        _load(apply_filter=True, filter_type="mahony")


def test_unknown_filter_type():
    with pytest.raises(ValueError, match="filter_type"):
        load_imu(FNAME, verbose=False, apply_filter=True, filter_type="kalman")
