"""Tests for imu_analysis.plotting (find_imu_columns, plot_imu).

The naming cases are shared with the R tests (analysis/R/tests/testthat/test-plotting.R).

Run from `analysis/python`:  uv run pytest
"""

import matplotlib

matplotlib.use("Agg")

import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from imu_analysis.ahrs import ekf, gravity_in_sensor_frame
from imu_analysis.plotting import find_imu_columns, plot_imu

# (column names, expected groups found)
NAMING_CASES = [
    (["time", "ax", "ay", "az", "gx", "gy", "gz"], {"acc": ["ax", "ay", "az"], "gyr": ["gx", "gy", "gz"]}),
    (["acc_x", "acc_y", "acc_z", "gyro_x", "gyro_y", "gyro_z"],
     {"acc": ["acc_x", "acc_y", "acc_z"], "gyr": ["gyro_x", "gyro_y", "gyro_z"]}),
    (["AccX", "AccY", "AccZ", "wx", "wy", "wz"], {"acc": ["AccX", "AccY", "AccZ"], "gyr": ["wx", "wy", "wz"]}),
    (["ax", "ay", "az", "gx", "gy", "gz", "AGx", "AGy", "AGz", "AnGx", "AnGy", "AnGz"],
     {"acc_g": ["AGx", "AGy", "AGz"], "acc_ng": ["AnGx", "AnGy", "AnGz"]}),
    (["ax", "ay", "az", "gx", "gy", "gz", "A_G_x", "A_G_y", "A_G_z", "A_nG_x", "A_nG_y", "A_nG_z"],
     {"acc_g": ["A_G_x", "A_G_y", "A_G_z"], "acc_ng": ["A_nG_x", "A_nG_y", "A_nG_z"]}),
    (["ax", "ay", "az", "gx", "gy", "gz", "A_Gx", "A_Gy", "A_Gz", "a_nGx", "a_nGy", "a_nGz"],
     {"acc_g": ["A_Gx", "A_Gy", "A_Gz"], "acc_ng": ["a_nGx", "a_nGy", "a_nGz"]}),
    (["ax", "ay", "az", "gx", "gy", "gz", "qx", "qy", "qz", "qw", "ax_G", "ay_G", "az_G", "ax_R", "ay_R", "az_R"],
     {"acc_g": ["ax_G", "ay_G", "az_G"], "acc_ng": ["ax_R", "ay_R", "az_R"], "quat": ["qw", "qx", "qy", "qz"]}),
    (["ax", "ay", "az", "gx", "gy", "gz", "w", "x", "y", "z"], {"quat": ["w", "x", "y", "z"], "acc_g": None}),
    (["ax", "ay", "gx", "gy", "gz"], {"acc": None, "gyr": ["gx", "gy", "gz"]}),
]


@pytest.mark.parametrize(("columns", "expected"), NAMING_CASES)
def test_find_imu_columns(columns, expected):
    found = find_imu_columns(columns)
    for group, cols in expected.items():
        assert found[group] == cols, group


def test_find_imu_columns_rejects_ambiguous_names():
    with pytest.raises(ValueError, match="Several columns"):
        find_imu_columns(["ax", "acc_x", "ay", "az"])


@pytest.fixture(scope="module")
def imu():
    """2 s of simulated rotation, with the EKF's quaternions and gravity."""
    rng = np.random.default_rng(0)
    n = 600
    gyr = np.column_stack([50 * np.sin(np.arange(n) / 30), 30 * np.cos(np.arange(n) / 40), rng.normal(0, 5, n)])
    acc = np.array([0.1, -0.2, 1.0]) + rng.normal(0, 0.05, (n, 3))
    df = pd.DataFrame(np.column_stack([acc, gyr]), columns=["ax", "ay", "az", "gx", "gy", "gz"])
    q = ekf(np.radians(gyr), acc, frequency=300.0)
    return df, q, gravity_in_sensor_frame(q)


def _ydata(ax):
    return [line.get_ydata() for line in ax.get_lines()]


def test_two_panels_without_gravity(imu):
    df, _, _ = imu
    fig, axes = plot_imu(df, sr=300.0, show=False)
    assert len(axes) == 2
    np.testing.assert_array_equal(_ydata(axes[0])[0], df["ax"])
    np.testing.assert_array_equal(_ydata(axes[1])[2], df["gz"])
    assert axes[1].get_xlabel() == "Time (s)"
    plt.close(fig)


def test_three_panels_with_gravity_columns(imu):
    df, _, g = imu
    d = df.assign(AGx=g[:, 0], AGy=g[:, 1], AGz=g[:, 2])
    fig, axes = plot_imu(d, show=False)
    assert len(axes) == 3
    lines = axes[0].get_lines()
    assert len(lines) == 6  # 3 raw, then 3 gravitational
    np.testing.assert_array_equal(lines[3].get_ydata(), g[:, 0])
    # raw acceleration in lighter colors
    assert mcolors.to_hex(lines[0].get_color()) != mcolors.to_hex(lines[3].get_color())
    # non-gravitational acceleration = raw - gravitational, when not given
    np.testing.assert_allclose(_ydata(axes[1])[0], df["ax"] - g[:, 0])
    assert axes[2].get_xlabel() == "Sample"  # no time column, no sr
    plt.close(fig)


def test_gravity_computed_from_quaternions(imu):
    df, q, g = imu
    d = df.join(pd.DataFrame(q, columns=["w", "x", "y", "z"]))
    fig, axes = plot_imu(d, show=False)
    assert len(axes) == 3
    np.testing.assert_allclose(axes[0].get_lines()[4].get_ydata(), g[:, 1])
    plt.close(fig)


def test_time_column_and_tlim(imu):
    df, _, _ = imu
    d = df.assign(time=np.arange(len(df)) / 300.0)
    fig, axes = plot_imu(d, tlim=(0.5, 1.0), show=False)
    t = axes[0].get_lines()[0].get_xdata()
    assert t.min() >= 0.5 and t.max() <= 1.0 and len(t) == 151
    plt.close(fig)


def test_missing_columns_raise(imu):
    df, _, _ = imu
    with pytest.raises(ValueError, match="angular velocity"):
        plot_imu(df.drop(columns="gz"), show=False)


def test_numeric_index_as_time(imu):
    df, _, _ = imu
    d = df.set_index(pd.Index(np.arange(len(df)) / 300.0 + 10.0))
    fig, axes = plot_imu(d, show=False)
    assert axes[-1].get_xlabel() == "Time (s)"
    assert axes[0].get_lines()[0].get_xdata()[0] == 10.0
    plt.close(fig)


def test_load_imu_output():
    """The columns of load_imu() (time, ax ... gz) give two panels against time."""
    from pathlib import Path

    csv = Path(__file__).resolve().parents[3] / "data" / "example_imu.csv"
    df = pd.read_csv(csv, nrows=3000)
    df.insert(0, "time", np.arange(len(df)) / 300.0)
    fig, axes = plot_imu(df.drop(columns="counter"), show=False)
    assert len(axes) == 2
    assert axes[-1].get_xlabel() == "Time (s)"
    plt.close(fig)


def test_gravity_columns_take_precedence_over_quaternions(imu):
    """With both (as load_imu(apply_filter=True) returns), the columns are plotted."""
    df, q, g = imu
    other_g = 0.5 * g  # differs from the gravity given by the quaternions
    d = df.join(pd.DataFrame(q, columns=["qw", "qx", "qy", "qz"]))
    d[["ax_G", "ay_G", "az_G"]] = other_g
    d[["ax_R", "ay_R", "az_R"]] = df[["ax", "ay", "az"]].to_numpy() - other_g
    cols = find_imu_columns(d.columns)
    assert cols["quat"] == ["qw", "qx", "qy", "qz"] and cols["acc_g"] == ["ax_G", "ay_G", "az_G"]
    fig, axes = plot_imu(d, show=False)
    assert len(axes) == 3
    np.testing.assert_array_equal(axes[0].get_lines()[3].get_ydata(), other_g[:, 0])
    np.testing.assert_array_equal(axes[1].get_lines()[0].get_ydata(), d["ax_R"])
    plt.close(fig)
