from __future__ import annotations

import math
import warnings
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle
from numba import njit
from scipy.optimize import least_squares
from scipy.stats import gaussian_kde

from scripts.load_imu_data import load_imu


@njit
def find_blocks_numba(indices: np.ndarray) -> list[np.ndarray]:
    """Find contiguous runs (blocks) in a sorted 1D array of sample indices.

    Numba-compiled replacement for `findblocksCpp(which(as < immth))$blocks`.
    """
    n = indices.shape[0]
    blocks: list[np.ndarray] = []
    if n == 0:
        return blocks

    start = 0
    for i in range(1, n):
        if indices[i] != indices[i - 1] + 1:
            blocks.append(indices[start:i].copy())
            start = i
    blocks.append(indices[start:n].copy())
    return blocks


# Accelerometer calibration fit ----

# Minimum number of immobility periods (holds) required for each model:
# 3 parameters (offsets only) or 6 parameters (offsets + stretch), plus a margin.
MIN_HOLDS_OFFSET = 4
MIN_HOLDS_STRETCH = 9

# An axis whose hold means never reach +COVERAGE_G and -COVERAGE_G (in g) is
# poorly constrained, especially for its stretch factor.
COVERAGE_G = 0.8


def acc_norm_residuals(par: np.ndarray, avals: np.ndarray) -> np.ndarray:
    """Per-hold deviation of the calibrated acceleration norm from 1 g.

    `par` holds the offsets `(ox, oy, oz)`, optionally followed by the stretch
    factors `(sx, sy, sz)`. Each residual is `norm(stretch * (a - offset)) - 1`.
    """
    stretch = par[3:6] if par.size == 6 else 1.0
    scaled = stretch * (avals - par[:3])
    return np.sqrt(np.sum(scaled * scaled, axis=1)) - 1.0


def _acc_norm_jacobian(par: np.ndarray, avals: np.ndarray) -> np.ndarray:
    """Analytical Jacobian of `acc_norm_residuals()` with respect to `par`."""
    stretch = par[3:6] if par.size == 6 else np.ones(3)
    diff = avals - par[:3]
    scaled = stretch * diff
    norms = np.sqrt(np.sum(scaled * scaled, axis=1))[:, None]
    d_offsets = -stretch * scaled / norms
    if par.size == 3:
        return d_offsets
    d_stretch = diff * scaled / norms
    return np.hstack([d_offsets, d_stretch])


def _least_squares_step(x0: np.ndarray, avals: np.ndarray, label: str) -> Any:
    """Run one least-squares fit and raise if it did not converge."""
    fit = least_squares(acc_norm_residuals, x0, jac=_acc_norm_jacobian, args=(avals,), method="lm")
    if not fit.success:
        raise RuntimeError(f"Accelerometer {label} fit did not converge: {fit.message}")
    return fit


def fit_acc_calibration(
    avals: pd.DataFrame | np.ndarray,
    stretch: bool = False,
    coverage_g: float = COVERAGE_G,
) -> dict[str, Any]:
    """Fit accelerometer offsets (and optionally stretch factors) to static holds.

    Minimizes the sum of squared deviations of the calibrated acceleration norm
    from 1 g, `sum_i (norm(stretch * (a_i - offset)) - 1)^2`, with
    `scipy.optimize.least_squares`. The fit runs in two steps: offsets only,
    then (if `stretch=True`) offsets and stretch factors together, starting
    from the step-1 offsets.

    Parameters
    ----------
    avals : DataFrame or array of shape (n, 3)
        Mean acceleration `(ax, ay, az)` in g for each of the `n` holds.
    stretch : bool, default=False
        If True, also fit one stretch (scale) factor per axis.
    coverage_g : float, default=0.8
        Warn if an axis never reaches `+coverage_g` and `-coverage_g` across holds.

    Returns
    -------
    dict
        `params` (offsets, then stretch factors if fitted), `std_errors`
        (approximate standard errors of `params`), `residuals` (per-hold norm
        deviation from 1 g), `rms`, `median_abs`, `max_abs` (summaries of the
        residuals) and `n_holds`.

    Raises
    ------
    ValueError
        If `avals` does not have 3 columns, or there are fewer holds than
        `MIN_HOLDS_OFFSET` (offsets only) or `MIN_HOLDS_STRETCH` (with stretch).
    RuntimeError
        If the optimizer does not converge.
    """
    arr = avals.to_numpy(dtype=float) if isinstance(avals, pd.DataFrame) else np.asarray(avals, dtype=float)
    if arr.ndim != 2 or arr.shape[1] != 3:
        raise ValueError("`avals` must have shape (n, 3): one row of mean (ax, ay, az) per hold.")

    n_holds = arr.shape[0]
    n_min = MIN_HOLDS_STRETCH if stretch else MIN_HOLDS_OFFSET
    if n_holds < n_min:
        model = "offsets and stretch factors" if stretch else "offsets"
        raise ValueError(f"Found {n_holds} immobility periods; at least {n_min} are needed to fit {model}.")

    weak_axes = [
        axis
        for axis, values in zip("xyz", arr.T)
        if values.max() < coverage_g or values.min() > -coverage_g
    ]
    if weak_axes:
        warnings.warn(
            f"Accelerometer axis/axes {', '.join(weak_axes)} never reach both +{coverage_g:g} g and "
            f"-{coverage_g:g} g across holds; their offset and stretch estimates are less certain. "
            "Consider adding holds in which these axes point straight up and straight down.",
            UserWarning,
            stacklevel=2,
        )

    # Step 1: offsets only
    fit = _least_squares_step(np.zeros(3), arr, "offset")
    # Step 2: offsets and stretch factors, starting from the step-1 offsets
    if stretch:
        fit = _least_squares_step(np.concatenate([fit.x, np.ones(3)]), arr, "offset and stretch")

    residuals = fit.fun
    n_par = fit.x.size
    dof = n_holds - n_par
    jtj = fit.jac.T @ fit.jac
    if dof > 0 and np.linalg.matrix_rank(jtj) == n_par:
        sigma2 = float(residuals @ residuals) / dof
        std_errors = np.sqrt(np.diag(sigma2 * np.linalg.inv(jtj)))
    else:
        std_errors = np.full(n_par, np.nan)

    abs_res = np.abs(residuals)
    return {
        "params": fit.x,
        "std_errors": std_errors,
        "residuals": residuals,
        "rms": float(np.sqrt(np.mean(residuals**2))),
        "median_abs": float(np.median(abs_res)),
        "max_abs": float(np.max(abs_res)),
        "n_holds": n_holds,
    }


def _estimate_hwhm_density(speeds: np.ndarray, bw: float = 0.001) -> tuple[np.ndarray, np.ndarray, float, float]:
    """Estimate KDE of angular speeds < 20 deg/s and compute mode and FWHM."""
    clipped = speeds[speeds < 20.0]
    if clipped.size < 2:
        clipped = speeds

    # Match R's density(..., bw = 0.001) bandwidth scaling approximately
    std = float(np.std(clipped, ddof=1)) if clipped.size > 1 else 1.0
    bw_factor = bw / std if std > 0 else "scott"
    kde = gaussian_kde(clipped, bw_method=bw_factor)

    x_min = max(0.0, float(np.min(clipped)))
    x_max = min(20.0, max(float(np.max(clipped)), x_min + 1e-3))
    x_grid = np.linspace(x_min, x_max, 2048)
    y_grid = kde(x_grid)

    wmax = int(np.argmax(y_grid))
    peak = float(y_grid[wmax])
    half_peak = 0.5 * peak
    mode = float(x_grid[wmax])

    left_x = float(np.interp(half_peak, y_grid[: wmax + 1], x_grid[: wmax + 1])) if wmax > 0 else mode
    right_x = (
        float(np.interp(half_peak, y_grid[wmax:][::-1], x_grid[wmax:][::-1]))
        if wmax < len(x_grid) - 1
        else mode
    )
    fw = max(right_x - left_x, 1e-6)
    return x_grid, y_grid, mode, fw


def compute_offsets(
    fname: str | Path,
    zs: float = 5.0,
    excl: float = 5.0,
    stretch: bool = False,
    verbose: bool = True,
    dest: str | Path | None = None,
    plot: bool = True,
    xcol: str = "#ff7f0e",
    ycol: str = "#2ca02c",
    zcol: str = "#1f77b4",
    **load_kwargs: Any,
) -> pd.DataFrame | None:
    """Compute IMU accelerometer and gyroscope offsets from immobility periods.

    Loads unmapped IMU data via `load_imu(..., remap=False)`, detects stationary
    intervals from the gyroscope angular-speed distribution using Numba-compiled
    block detection, estimates gyroscope biases and accelerometer offsets (plus
    optional stretch factors), and optionally writes the resulting table to
    `dest`.

    If `plot=True`, draws a diagnostic figure: the angular-speed density with
    the immobility threshold, and the acceleration time series with the
    detected immobility periods shaded. In Jupyter the figure is displayed
    below the cell; in a script, call `matplotlib.pyplot.show()` to display it.
    Nothing is written to disk except the table, when `dest` is given.

    Accelerometer parameters are fitted by least squares with
    `fit_acc_calibration()`; its full output (standard errors and per-hold
    residuals) is stored in `result.attrs["acc_fit"]`.
    """
    file_path = Path(fname)
    data = load_imu(file_path, remap=False, verbose=verbose, **load_kwargs)

    acc_cols = ["ax", "ay", "az"]
    gyr_cols = ["gx", "gy", "gz"]

    # Sampling frequency from time vector
    if "time" in data.columns and len(data) > 1:
        dt = float(np.median(np.diff(data["time"].to_numpy(dtype=float))))
        sf = 1.0 / dt if dt > 0 else float(load_kwargs.get("sf", 300.0))
        tvec = data["time"].to_numpy(dtype=float)
    else:
        sf = float(load_kwargs.get("sf", 300.0))
        tvec = np.arange(len(data), dtype=float) / sf

    # Angular speed distribution and immobility threshold
    gyr_arr = data[gyr_cols].to_numpy(dtype=float)
    speeds = np.sqrt(np.sum(gyr_arr * gyr_arr, axis=1))
    x_grid, y_grid, mode, fw = _estimate_hwhm_density(speeds, bw=0.001)
    immth = mode + zs * fw

    # Detect contiguous immobility blocks (0-based indices)
    low_idx = np.flatnonzero(speeds < immth).astype(np.int64)
    blocks = find_blocks_numba(low_idx)
    min_len = int(round(sf))
    blocks = [b for b in blocks if b.size >= min_len]

    if not blocks:
        if verbose:
            print(f"Found no immobility periods in {file_path.name}.")
        return None

    if verbose:
        plural = "s" if len(blocks) > 1 else ""
        print(f"Found {len(blocks)} immobility period{plural} in {file_path.name}.")

    # Trim safety margin (excl%) from each side of every block
    imm_periods: list[tuple[int, int]] = []
    for b in blocks:
        start_idx = int(b[0])
        end_idx = int(b[-1])
        edge = 1e-2 * excl * (end_idx - start_idx)
        trim_start = max(0, min(len(data) - 1, int(math.ceil(start_idx + edge))))
        trim_end = max(trim_start, min(len(data) - 1, int(math.floor(end_idx - edge))))
        imm_periods.append((trim_start, trim_end))

    # Diagnostic figure with 1:3 layout
    acc_arr = data[acc_cols].to_numpy(dtype=float)
    a_max = 1.05 * float(np.max(np.abs(acc_arr)))

    if plot:
        fig = plt.figure(figsize=(9.0, 3.5), layout="constrained")
        gs = fig.add_gridspec(1, 4, wspace=0.35)
        ax_hist = fig.add_subplot(gs[0, 0])
        ax_ts = fig.add_subplot(gs[0, 1:])

        ax_hist.plot(x_grid, y_grid, color="black", linewidth=1.2)
        ax_hist.axvline(immth, color="red", linewidth=1.5)
        ax_hist.set_xlim(0.0, mode + 10.0 * fw)
        ax_hist.set_xlabel("Angular speed (deg/s)")
        ax_hist.set_ylabel("Density")

        ax_ts.plot(tvec, data["ax"], color=xcol, linewidth=0.8, label="ax")
        ax_ts.plot(tvec, data["ay"], color=ycol, linewidth=0.8, label="ay")
        ax_ts.plot(tvec, data["az"], color=zcol, linewidth=0.8, label="az")
        ax_ts.set_ylim(-a_max, a_max)
        ax_ts.set_xlabel("Time (s)")
        ax_ts.set_ylabel("Acceleration (g)")
        ax_ts.set_title(file_path.name)

        for start_idx, end_idx in imm_periods:
            t0 = tvec[start_idx]
            t1 = tvec[end_idx]
            rect = Rectangle(
                (t0, -a_max),
                max(t1 - t0, 0.0),
                2.0 * a_max,
                facecolor=(0.0, 0.0, 0.0, 0.1),
                edgecolor="none",
            )
            ax_ts.add_patch(rect)

    # Gyroscope offsets (mean across all trimmed immobility frames)
    gyr_indices = np.concatenate([np.arange(s, e + 1) for s, e in imm_periods])
    offsets_gyr = np.mean(gyr_arr[gyr_indices], axis=0)

    # Per-hold mean acceleration values
    avals = pd.DataFrame(
        [np.mean(acc_arr[s : e + 1], axis=0) for s, e in imm_periods],
        columns=acc_cols,
    )

    # Accelerometer offsets (and optional stretch factors), least-squares fit
    fit = fit_acc_calibration(avals, stretch=stretch)
    acc_row = fit["params"]
    if stretch:
        gyr_row = np.concatenate([offsets_gyr, np.full(3, np.nan, dtype=float)])
        columns = [
            "offset.x",
            "offset.y",
            "offset.z",
            "stretch.x",
            "stretch.y",
            "stretch.z",
        ]
    else:
        gyr_row = offsets_gyr
        columns = ["offset.x", "offset.y", "offset.z"]

    if verbose:
        print(
            f"Accelerometer fit on {fit['n_holds']} holds: |norm - 1| median {fit['median_abs']:.4f} g, "
            f"max {fit['max_abs']:.4f} g."
        )
        print("Standard errors: " + ", ".join(f"{c} {s:.4f}" for c, s in zip(columns, fit["std_errors"])))

    res = pd.DataFrame(
        np.vstack([acc_row, gyr_row]),
        index=["acc", "gyr"],
        columns=columns,
    )
    res.attrs["acc_fit"] = fit

    if dest is not None:
        dest_path = Path(dest)
        res.to_csv(dest_path, sep=" ")

    return res