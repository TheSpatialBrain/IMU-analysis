"""Tests for the Numba attitude filters in imu_analysis.ahrs.

The comparison tests check that the Numba ports reproduce the `ahrs` package
(version 0.4.0, a development dependency) to floating-point precision, on
simulated data and on the project's calibration recording. They are skipped
if `ahrs` is not installed. The other tests do not need `ahrs`.

Run from `analysis/python`:  uv run pytest
"""

import io
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
import pytest

from imu_analysis.ahrs import acc2q, ekf, gravity_in_sensor_frame, madgwick, mahony

FREQ = 300.0
DATA_FILE = Path(__file__).resolve().parents[3] / "data" / "calibration_data.txt"

# (our function, ahrs class name, our keyword arguments, matching ahrs keyword arguments)
CASES = [
    ("madgwick-default", madgwick, "Madgwick", {}, {}),
    ("madgwick-gain", madgwick, "Madgwick", {"gain": 0.1}, {"gain": 0.1}),
    ("mahony-default", mahony, "Mahony", {}, {}),
    (
        "mahony-gains-bias",
        mahony,
        "Mahony",
        {"k_P": 0.5, "k_I": 0.1, "b0": np.array([0.01, -0.02, 0.005])},
        {"k_P": 0.5, "k_I": 0.1, "b0": np.array([0.01, -0.02, 0.005])},
    ),
    ("ekf-default", ekf, "EKF", {}, {}),
    ("ekf-noises", ekf, "EKF", {"var_gyr": 0.01, "var_acc": 0.1}, {"var_gyr": 0.01, "var_acc": 0.1}),
    ("ekf-enu", ekf, "EKF", {"frame": "ENU"}, {"frame": "ENU"}),
]


@pytest.fixture(scope="module")
def ahrs_pkg():
    ahrs = pytest.importorskip("ahrs")
    from importlib.metadata import version

    if version("ahrs") != "0.4.0":
        pytest.skip("comparison tests are written for ahrs 0.4.0")
    return ahrs


@pytest.fixture(scope="module")
def simulated(ahrs_pkg):
    """10 s of simulated gyroscope and accelerometer data at 300 Hz (fixed seed)."""
    sensors = ahrs_pkg.Sensors(num_samples=3000, freq=FREQ, rng=np.random.default_rng(0))
    return np.asarray(sensors.gyroscopes, float), np.asarray(sensors.accelerometers, float)


@pytest.fixture(scope="module")
def recorded():
    """First 10 s of the project's calibration recording (gyroscope converted to rad/s)."""
    if not DATA_FILE.is_file():
        pytest.skip(f"{DATA_FILE} not found")
    from imu_analysis.io import load_imu

    with redirect_stdout(io.StringIO()), pytest.warns(UserWarning):
        data = load_imu(DATA_FILE, remap=False, verbose=False)
    data = data.iloc[:3000]
    return np.radians(data[["gx", "gy", "gz"]].to_numpy(float)), data[["ax", "ay", "az"]].to_numpy(float)


# Agreement with ahrs 0.4.0 ----


@pytest.mark.parametrize("dataset", ["simulated", "recorded"])
@pytest.mark.parametrize(("case", "ours", "ahrs_name", "kwargs", "ahrs_kwargs"), CASES, ids=[c[0] for c in CASES])
def test_matches_ahrs(request, ahrs_pkg, dataset, case, ours, ahrs_name, kwargs, ahrs_kwargs):
    gyr, acc = request.getfixturevalue(dataset)
    expected = getattr(ahrs_pkg.filters, ahrs_name)(gyr=gyr, acc=acc, frequency=FREQ, **ahrs_kwargs).Q
    result = ours(gyr, acc, FREQ, **kwargs)

    np.testing.assert_allclose(result, expected, rtol=0, atol=1e-10)


def _long_random_input():
    """12000 random samples: long enough for rounding errors to build up in the EKF."""
    rng = np.random.default_rng(7)
    n = 12000
    gyr = rng.normal(0, 0.5, (n, 3))
    acc = np.array([0.0, 0.0, 1.0]) + rng.normal(0, 0.1, (n, 3))
    return gyr, acc


# Small accelerometer noise, as used in DISSeCT (Fayat et al., 2021)
SMALL_ACC_NOISE = {"var_gyr": 0.75, "var_acc": 2e-3}


def test_ekf_small_acc_noise_matches_ahrs(ahrs_pkg):
    gyr, acc = _long_random_input()
    expected = ahrs_pkg.filters.EKF(gyr=gyr, acc=acc, frequency=FREQ, **SMALL_ACC_NOISE).Q
    result = ekf(gyr, acc, FREQ, **SMALL_ACC_NOISE)

    np.testing.assert_allclose(result, expected, rtol=0, atol=1e-9)


def test_acc2q_matches_ahrs(ahrs_pkg):
    from ahrs.common.orientation import acc2q as ahrs_acc2q

    rng = np.random.default_rng(1)
    for a in rng.normal(size=(50, 3)):
        np.testing.assert_allclose(acc2q(a), ahrs_acc2q(a.copy()), rtol=0, atol=1e-12)


# Behaviour without ahrs ----


@pytest.mark.parametrize("fn", [madgwick, mahony, ekf], ids=["madgwick", "mahony", "ekf"])
def test_output_conventions(fn):
    rng = np.random.default_rng(2)
    gyr = rng.normal(0, 0.5, (200, 3))
    acc = np.array([0.1, -0.2, 1.0]) + rng.normal(0, 0.01, (200, 3))
    Q = fn(gyr, acc, FREQ)

    assert Q.shape == (200, 4)
    np.testing.assert_allclose(np.linalg.norm(Q, axis=1), 1.0, atol=1e-12)
    np.testing.assert_allclose(Q[0], acc2q(acc[0]))
    q0 = np.array([2.0, 0.0, 0.0, 0.0])
    np.testing.assert_allclose(fn(gyr, acc, FREQ, q0=q0)[0], [1.0, 0.0, 0.0, 0.0])


@pytest.mark.parametrize("fn", [madgwick, mahony, ekf], ids=["madgwick", "mahony", "ekf"])
def test_converges_to_static_tilt(fn):
    # Sensor at rest, tilted; the filter starts from the wrong (level) orientation.
    rng = np.random.default_rng(3)
    true_up = np.array([0.3, -0.5, 0.8]) / np.linalg.norm([0.3, -0.5, 0.8])
    n = int(60 * FREQ)
    acc = true_up + rng.normal(0, 0.01, (n, 3))
    gyr = rng.normal(0, 1e-3, (n, 3))  # small noise, no bias
    Q = fn(gyr, acc, FREQ, q0=np.array([1.0, 0.0, 0.0, 0.0]))

    g_end = gravity_in_sensor_frame(Q[-1])
    angle = np.degrees(np.arccos(np.clip(g_end @ true_up, -1.0, 1.0)))
    assert angle < 1.0


def test_ekf_stable_with_small_acc_noise():
    # Regression test: computing the Kalman gain as (H P_t)^T instead of
    # P_t H^T made the filter diverge to NaN after about 8000 samples here.
    gyr, acc = _long_random_input()
    Q = ekf(gyr, acc, FREQ, **SMALL_ACC_NOISE)

    assert np.all(np.isfinite(Q))
    np.testing.assert_allclose(np.linalg.norm(Q, axis=1), 1.0, atol=1e-12)


def test_gravity_of_acc2q_is_the_measured_direction():
    rng = np.random.default_rng(4)
    acc = rng.normal(size=(20, 3))
    for a in acc:
        np.testing.assert_allclose(gravity_in_sensor_frame(acc2q(a)), a / np.linalg.norm(a), atol=1e-12)
    G = gravity_in_sensor_frame(np.array([acc2q(a) for a in acc]))
    assert G.shape == (20, 3)


def test_zero_acc_gives_identity():
    np.testing.assert_array_equal(acc2q(np.zeros(3)), [1.0, 0.0, 0.0, 0.0])


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"acc": np.ones((10, 2))}, r"shape \(n, 3\)"),
        ({"acc": np.ones((9, 3))}, r"shape \(n, 3\)"),
        ({"acc": np.full((10, 3), np.nan)}, "NaN"),
        ({"frequency": 0.0}, "frequency"),
        ({"q0": np.zeros(4)}, "q0"),
    ],
)
def test_rejects_invalid_input(kwargs, message):
    args = {"gyr": np.zeros((10, 3)), "acc": np.ones((10, 3)), "frequency": FREQ} | kwargs
    with pytest.raises(ValueError, match=message):
        madgwick(**args)


def test_ekf_rejects_unknown_frame():
    with pytest.raises(ValueError, match="frame"):
        ekf(np.zeros((10, 3)), np.ones((10, 3)), FREQ, frame="XYZ")


# Mahony gyroscope bias (return_bias) ----


@pytest.mark.parametrize("dataset", ["simulated", "recorded"])
def test_mahony_bias_matches_ahrs(request, ahrs_pkg, dataset):
    # ahrs keeps only the final bias estimate (attribute `b`); compare it with
    # the last row of our bias history.
    gyr, acc = request.getfixturevalue(dataset)
    b0 = np.array([0.01, -0.02, 0.005])
    reference = ahrs_pkg.filters.Mahony(gyr=gyr, acc=acc, frequency=FREQ, b0=b0.copy())
    Q, bias = mahony(gyr, acc, FREQ, b0=b0, return_bias=True)

    np.testing.assert_allclose(Q, reference.Q, rtol=0, atol=1e-10)
    np.testing.assert_allclose(bias[-1], reference.b, rtol=0, atol=1e-12)


def test_mahony_return_bias_output():
    rng = np.random.default_rng(5)
    gyr = rng.normal(0, 0.5, (100, 3))
    acc = np.array([0.0, 0.0, 1.0]) + rng.normal(0, 0.01, (100, 3))
    b0 = np.array([0.1, 0.2, 0.3])
    Q, bias = mahony(gyr, acc, FREQ, b0=b0, return_bias=True)

    assert bias.shape == (100, 3)
    np.testing.assert_array_equal(bias[0], b0)
    np.testing.assert_array_equal(Q, mahony(gyr, acc, FREQ, b0=b0))


def test_mahony_estimates_constant_bias_of_horizontal_axes():
    # Level sensor at rest whose gyroscope has a constant bias. The x and y
    # biases make the estimate tilt, so the integral term learns them; the z
    # bias (rotation about the vertical) is not observable from gravity.
    rng = np.random.default_rng(6)
    true_bias = np.array([0.02, -0.01, 0.005])  # rad/s
    n = int(60 * FREQ)
    gyr = true_bias + rng.normal(0, 1e-3, (n, 3))
    acc = np.array([0.0, 0.0, 1.0]) + rng.normal(0, 0.005, (n, 3))
    _, bias = mahony(gyr, acc, FREQ, return_bias=True)

    np.testing.assert_allclose(bias[-1, :2], true_bias[:2], atol=1e-3)
    assert abs(bias[-1, 2]) < 1e-3  # z bias not learned while the sensor stays level
