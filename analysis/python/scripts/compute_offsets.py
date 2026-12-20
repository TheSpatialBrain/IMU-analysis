from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle
from numba import njit
from scipy.optimize import minimize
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


def acc_offset_optim(par: np.ndarray, data: pd.DataFrame | np.ndarray) -> float:
    """Objective function for accelerometer bias-only optimization.

    Minimizes sum(|norm(acc - offset) - 1|).
    """
    arr = data.to_numpy(dtype=float) if isinstance(data, pd.DataFrame) else np.asarray(data, dtype=float)
    diff = arr - par[:3]
    norms = np.sqrt(np.sum(diff * diff, axis=1))
    return float(np.sum(np.abs(norms - 1.0)))


def acc_offset_stretch_optim(par: np.ndarray, data: pd.DataFrame | np.ndarray) -> float:
    """Objective function for joint accelerometer bias and stretch optimization.

    Minimizes sum(|norm(stretch * (acc - offset)) - 1|).
    """
    arr = data.to_numpy(dtype=float) if isinstance(data, pd.DataFrame) else np.asarray(data, dtype=float)
    offsets = par[:3]
    stretch = par[3:6]
    scaled = stretch * (arr - offsets)
    norms = np.sqrt(np.sum(scaled * scaled, axis=1))
    return float(np.sum(np.abs(norms - 1.0)))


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
    xcol: str = "#ff7f0e",
    ycol: str = "#2ca02c",
    zcol: str = "#1f77b4",
    **load_kwargs: Any,
) -> pd.DataFrame | None:
    """Compute IMU accelerometer and gyroscope offsets from immobility periods.

    Loads unmapped IMU data via `load_imu(..., remap=False)`, detects stationary
    intervals from the gyroscope angular-speed distribution using Numba-compiled
    block detection, estimates gyroscope biases and accelerometer offsets (plus
    optional stretch factors), saves a diagnostic PDF alongside `fname`, and
    optionally writes the resulting table to `dest`.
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

    dest_pdf = file_path.with_suffix(".pdf")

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

    # Save diagnostic PDF with 1:3 layout
    acc_arr = data[acc_cols].to_numpy(dtype=float)
    a_max = 1.05 * float(np.max(np.abs(acc_arr)))

    with PdfPages(dest_pdf) as pdf:
        fig = plt.figure(figsize=(9.0, 3.5))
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

        fig.tight_layout()
        pdf.savefig(fig)
        plt.close(fig)

    # Gyroscope offsets (mean across all trimmed immobility frames)
    gyr_indices = np.concatenate([np.arange(s, e + 1) for s, e in imm_periods])
    offsets_gyr = np.mean(gyr_arr[gyr_indices], axis=0)

    # Per-hold mean acceleration values
    avals = pd.DataFrame(
        [np.mean(acc_arr[s : e + 1], axis=0) for s, e in imm_periods],
        columns=acc_cols,
    )

    if stretch:
        x0 = np.array([0.0, 0.0, 0.0, 1.0, 1.0, 1.0], dtype=float)
        opt_acc = minimize(acc_offset_stretch_optim, x0=x0, args=(avals,), method="Nelder-Mead")
        acc_row = opt_acc.x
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
        x0 = np.zeros(3, dtype=float)
        opt_acc = minimize(acc_offset_optim, x0=x0, args=(avals,), method="Nelder-Mead")
        acc_row = opt_acc.x
        gyr_row = offsets_gyr
        columns = ["offset.x", "offset.y", "offset.z"]

    res = pd.DataFrame(
        np.vstack([acc_row, gyr_row]),
        index=["acc", "gyr"],
        columns=columns,
    )

    if dest is not None:
        dest_path = Path(dest)
        res.to_csv(dest_path, sep=" ")

    return res