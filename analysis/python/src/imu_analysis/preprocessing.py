"""Preprocessing of IMU signals before attitude estimation: offsets and saturation."""

import numpy as np
import pandas as pd
from scipy.interpolate import CubicSpline


def interpolate_saturated(X, threshold: float):
    """Replace saturated samples by cubic-spline interpolation, column by column.

    A sensor channel saturates when the measured quantity exceeds its full-scale
    range (e.g. a gyroscope set to +-1000 deg/s during a fast head movement): the
    readings then stay at the limit of the range. This function treats the
    samples whose absolute value is above `threshold` as missing and replaces
    them by a natural cubic spline through the other samples of the same column.
    The other samples are left unchanged.

    The samples are assumed to be equally spaced in time.

    Parameters
    ----------
    X : array-like of shape (n,) or (n, k), pandas Series or DataFrame
        Signals, one column per channel (e.g. gx, gy, gz).
    threshold : float
        Samples with an absolute value strictly above `threshold` are replaced.
        Set it just below the full-scale range of the sensor, in the units of
        `X` (e.g. 999 for a gyroscope set to +-1000 deg/s).

    Returns
    -------
    numpy.ndarray, pandas Series or DataFrame
        A copy of `X`, of the same type and shape (with the same index and
        columns for pandas objects), with the saturated samples interpolated.
        The input is not modified.

    Raises
    ------
    ValueError
        If `X` contains NaN or infinite values, if `threshold` is not a
        positive number, or if the first or last sample of a column is
        saturated (the spline cannot extrapolate) or a column has fewer than
        two unsaturated samples.
    """
    if not (np.isscalar(threshold) and np.isfinite(threshold) and threshold > 0):
        raise ValueError("`threshold` must be a positive number.")

    values = np.array(X, dtype=float)  # copy: the input is not modified
    was_1d = values.ndim == 1
    if was_1d:
        values = values[:, np.newaxis]
    if values.ndim != 2 or values.shape[0] == 0:
        raise ValueError("`X` must have shape (n,) or (n, k) with n > 0.")
    if not np.all(np.isfinite(values)):
        raise ValueError("`X` must not contain NaN or infinite values.")

    t = np.arange(values.shape[0], dtype=float)
    for j in range(values.shape[1]):
        x = values[:, j]
        saturated = np.abs(x) > threshold
        if not saturated.any():
            continue
        if saturated[0] or saturated[-1]:
            raise ValueError(f"Column {j}: the first and last samples must not be saturated (no extrapolation).")
        if np.count_nonzero(~saturated) < 2:
            raise ValueError(f"Column {j}: at least two samples must be unsaturated.")
        spline = CubicSpline(t[~saturated], x[~saturated], bc_type="natural")
        x[saturated] = spline(t[saturated])

    if was_1d:
        values = values[:, 0]
    if isinstance(X, pd.DataFrame):
        return pd.DataFrame(values, index=X.index, columns=X.columns)
    if isinstance(X, pd.Series):
        return pd.Series(values, index=X.index, name=X.name)
    return values


_OFFSET_COLS = ["offset.x", "offset.y", "offset.z"]
_STRETCH_COLS = ["stretch.x", "stretch.y", "stretch.z"]


def subtract_offsets(data, offsets, col_acc=("ax", "ay", "az"), col_gyr=("gx", "gy", "gz")):
    """Correct the accelerometer and gyroscope with the offsets of `compute_offsets()`.

    The corrected signals are ``gyr - offset_gyr`` and
    ``stretch * (acc - offset_acc)`` (element-wise, per axis; no stretch if
    `offsets` has no stretch columns), as in the calibration model of
    `fit_acc_calibration()`.

    The offsets are computed in the sensor's own axes (`compute_offsets()`
    loads the data with ``remap=False``): apply them before any change of axes,
    e.g. with ``load_imu(..., offsets=offsets)``, which does so before aligning
    the axes to the head reference frame.

    Parameters
    ----------
    data : pandas.DataFrame
        IMU signals, e.g. from ``load_imu(..., remap=False)``. Other columns
        (time, temperature) are kept unchanged.
    offsets : pandas.DataFrame
        Output of `compute_offsets()`: rows ``"acc"`` and ``"gyr"``, columns
        ``offset.x``, ``offset.y``, ``offset.z`` and, optionally,
        ``stretch.x``, ``stretch.y``, ``stretch.z`` (used for the
        accelerometer only).
    col_acc, col_gyr : sequence of 3 str
        Names of the accelerometer and gyroscope columns of `data`.

    Returns
    -------
    pandas.DataFrame
        A corrected copy of `data`, with the same index and columns. The input
        is not modified.
    """
    col_acc, col_gyr = list(col_acc), list(col_gyr)
    if not isinstance(data, pd.DataFrame):
        raise TypeError("`data` must be a pandas DataFrame.")
    if not isinstance(offsets, pd.DataFrame):
        raise TypeError("`offsets` must be a pandas DataFrame, as returned by `compute_offsets()`.")
    missing = [c for c in col_acc + col_gyr if c not in data.columns]
    if missing:
        raise ValueError(f"`data` has no column(s) {missing}.")
    if not {"acc", "gyr"} <= set(offsets.index) or not set(_OFFSET_COLS) <= set(offsets.columns):
        raise ValueError("`offsets` must have rows 'acc' and 'gyr' and columns offset.x, offset.y, offset.z.")

    o_acc = offsets.loc["acc", _OFFSET_COLS].to_numpy(dtype=float)
    o_gyr = offsets.loc["gyr", _OFFSET_COLS].to_numpy(dtype=float)
    stretch = None
    if any(c in offsets.columns for c in _STRETCH_COLS):
        if not set(_STRETCH_COLS) <= set(offsets.columns):
            raise ValueError("`offsets` must have all three stretch columns, or none.")
        stretch = offsets.loc["acc", _STRETCH_COLS].to_numpy(dtype=float)
    for name, values in (("accelerometer offsets", o_acc), ("gyroscope offsets", o_gyr),
                         ("stretch factors", stretch if stretch is not None else np.ones(3))):
        if not np.all(np.isfinite(values)):
            raise ValueError(f"The {name} must be finite numbers.")

    out = data.copy()
    acc = data[col_acc].to_numpy(dtype=float) - o_acc
    if stretch is not None:
        acc = acc * stretch
    out[col_acc] = acc
    out[col_gyr] = data[col_gyr].to_numpy(dtype=float) - o_gyr
    return out
