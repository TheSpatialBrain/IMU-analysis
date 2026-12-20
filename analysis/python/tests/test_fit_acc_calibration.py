"""Tests for the accelerometer calibration fit (`fit_acc_calibration`).

Each test builds synthetic "holds" (mean accelerometer readings during static
poses) from known offsets and stretch factors, then checks that the fit
recovers them.

The sensor model inverted by the fit is: true gravity (unit norm, in g) =
stretch * (measured - offset). A sensor with offset `o` and stretch `s`
therefore reads `measured = gravity / s + o`.

Run from `analysis/python`:  uv run pytest
"""

import math

import numpy as np
import pytest

from scripts.compute_offsets import (
    MIN_HOLDS_OFFSET,
    MIN_HOLDS_STRETCH,
    fit_acc_calibration,
)
from scripts.compute_rotation_sequence import fibonacci_sphere

TRUE_OFFSETS = np.array([0.025, -0.018, 0.031])
TRUE_STRETCH = np.array([1.02, 0.97, 1.01])


def make_holds(
    directions: np.ndarray,
    offsets: np.ndarray = TRUE_OFFSETS,
    stretch: np.ndarray = TRUE_STRETCH,
    noise_g: float = 0.0,
    seed: int = 0,
) -> np.ndarray:
    """Simulate per-hold mean accelerometer readings for given gravity directions."""
    gravity = directions / np.linalg.norm(directions, axis=1, keepdims=True)
    measured = gravity / stretch + offsets
    if noise_g > 0:
        measured = measured + np.random.default_rng(seed).normal(0.0, noise_g, measured.shape)
    return measured


def test_recovers_offsets_and_stretch_without_noise():
    holds = make_holds(fibonacci_sphere(27))
    fit = fit_acc_calibration(holds, stretch=True)

    np.testing.assert_allclose(fit["params"][:3], TRUE_OFFSETS, atol=1e-8)
    np.testing.assert_allclose(fit["params"][3:], TRUE_STRETCH, atol=1e-8)
    assert fit["max_abs"] < 1e-8
    assert fit["n_holds"] == 27


def test_recovers_offsets_and_stretch_with_noise():
    # 1 mg noise on each hold mean, similar to the example recording
    holds = make_holds(fibonacci_sphere(27), noise_g=0.001)
    fit = fit_acc_calibration(holds, stretch=True)

    np.testing.assert_allclose(fit["params"][:3], TRUE_OFFSETS, atol=0.002)
    np.testing.assert_allclose(fit["params"][3:], TRUE_STRETCH, atol=0.005)
    # The true values should lie within a few standard errors of the estimates
    true_params = np.concatenate([TRUE_OFFSETS, TRUE_STRETCH])
    assert np.all(np.abs(fit["params"] - true_params) < 4 * fit["std_errors"])


def test_offsets_only_model():
    holds = make_holds(fibonacci_sphere(12), stretch=np.ones(3))
    fit = fit_acc_calibration(holds, stretch=False)

    assert fit["params"].shape == (3,)
    np.testing.assert_allclose(fit["params"], TRUE_OFFSETS, atol=1e-8)


def test_stretch_fit_is_never_worse_than_offsets_only():
    # The stretch model contains the offsets-only model (stretch = 1), so its
    # residuals can only be smaller. The previous Nelder-Mead fit broke this.
    holds = make_holds(fibonacci_sphere(27), noise_g=0.001)
    rms_offsets = fit_acc_calibration(holds, stretch=False)["rms"]
    rms_stretch = fit_acc_calibration(holds, stretch=True)["rms"]

    assert rms_stretch <= rms_offsets + 1e-12


@pytest.mark.parametrize(
    ("stretch", "n_min"),
    [(False, MIN_HOLDS_OFFSET), (True, MIN_HOLDS_STRETCH)],
)
def test_too_few_holds_raises(stretch, n_min):
    holds = make_holds(fibonacci_sphere(n_min - 1))
    with pytest.raises(ValueError, match="immobility periods"):
        fit_acc_calibration(holds, stretch=stretch)


def test_warns_when_axes_never_point_up_or_down():
    # Gravity directions with the sensor mounted at 45 deg about z, as on the
    # rig: x and y never exceed about 0.71 g.
    angles = np.linspace(0.0, 2.0 * math.pi, 27, endpoint=False)
    directions = np.column_stack(
        [np.cos(angles) / math.sqrt(2), np.cos(angles) / math.sqrt(2), np.sin(angles)]
    )
    directions = np.vstack([directions, [[0.5, -0.5, math.sqrt(0.5)], [-0.5, 0.5, -math.sqrt(0.5)]]])
    holds = make_holds(directions, stretch=np.ones(3))

    with pytest.warns(UserWarning, match="x, y never reach"):
        fit_acc_calibration(holds, stretch=False)


def test_rejects_wrong_shape():
    with pytest.raises(ValueError, match=r"shape \(n, 3\)"):
        fit_acc_calibration(np.zeros((10, 2)))
