"""Plots of IMU signals and of the outputs of AHRS filters."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .ahrs import gravity_in_sensor_frame

# Patterns matched against column names with separators (_ . - space) removed,
# in lower case. The captured group is the axis.
_PATTERNS = {
    "acc": [r"^(?:a|acc|accel)([xyz])$"],
    "gyr": [r"^(?:g|gyr|gyro|w|omega)([xyz])$"],
    "acc_g": [r"^(?:a|acc)g([xyz])$", r"^(?:a|acc)([xyz])g$"],
    "acc_ng": [r"^(?:a|acc)(?:ng|r)([xyz])$", r"^(?:a|acc)([xyz])(?:ng|r)$"],
    "quat": [r"^q?([wxyz])$"],
}
_AXES = {"acc": "xyz", "gyr": "xyz", "acc_g": "xyz", "acc_ng": "xyz", "quat": "wxyz"}


def _key(name) -> str:
    return re.sub(r"[\s_.\-]", "", str(name)).lower()


def find_imu_columns(columns: Iterable) -> dict[str, list | None]:
    """Find the columns of IMU signals and AHRS outputs from their names.

    Names are compared without separators (``_``, ``.``, ``-``, spaces) and
    without regard to case. Recognized names, for each axis (``x`` shown):

    - acceleration (``"acc"``): ``ax``, ``acc_x``, ``accX``, ``accel_x``;
    - angular velocity (``"gyr"``): ``gx``, ``gyr_x``, ``gyro_x``, ``wx``, ``omega_x``;
    - gravitational acceleration (``"acc_g"``): ``AGx``, ``A_G_x``, ``A_Gx``,
      ``acc_g_x``, ``ax_G``;
    - non-gravitational acceleration (``"acc_ng"``): ``AnGx``, ``A_nG_x``,
      ``a_nGx``, ``ax_nG``, ``ax_R``;
    - quaternions (``"quat"``): ``qw``, ``qx``, ``qy``, ``qz`` or ``w``, ``x``,
      ``y``, ``z``.

    Parameters
    ----------
    columns : iterable
        Column names, e.g. ``df.columns``.

    Returns
    -------
    dict
        For each group (``"acc"``, ``"gyr"``, ``"acc_g"``, ``"acc_ng"``,
        ``"quat"``), the list of the column names in axis order (x, y, z; or w,
        x, y, z for quaternions), or None if any axis is missing.

    Raises
    ------
    ValueError
        If several columns match the same axis of a group.
    """
    found: dict[str, dict[str, list]] = {group: {} for group in _PATTERNS}
    for col in columns:
        key = _key(col)
        for group, patterns in _PATTERNS.items():
            for pattern in patterns:
                m = re.match(pattern, key)
                if m:
                    found[group].setdefault(m.group(1), []).append(col)
                    break
    result: dict[str, list | None] = {}
    for group, axes in _AXES.items():
        cols = found[group]
        ambiguous = {axis: names for axis, names in cols.items() if len(names) > 1}
        if ambiguous:
            raise ValueError(f"Several columns match the same axis ({group}): {ambiguous}.")
        result[group] = [cols[axis][0] for axis in axes] if all(axis in cols for axis in axes) else None
    return result


def _lighten(color: str, amount: float) -> tuple[float, float, float]:
    """Mix `color` with white: 0 keeps the color, 1 gives white."""
    import matplotlib.colors as mcolors

    rgb = np.array(mcolors.to_rgb(color))
    return tuple(rgb + (1.0 - rgb) * amount)


def plot_imu(
    data: pd.DataFrame,
    sr: float | None = None,
    tlim: tuple[float, float] | None = None,
    title: str | None = None,
    colors: Sequence[str] = ("#D55E00", "#009E73", "#0072B2"),
    lighten: float = 0.6,
    figsize: tuple[float, float] | None = None,
    show: bool = True,
):
    """Plot IMU signals, and the outputs of an AHRS filter when present.

    The columns are found from their names with `find_imu_columns()`. The data
    must have 3-axis acceleration and angular velocity columns. Then:

    - **Without gravity information**, two panels: the acceleration (3 axes
      overlaid), then the angular velocity.
    - **With gravity information** (gravitational acceleration columns, or
      quaternions, from which it is computed with `gravity_in_sensor_frame()`),
      three panels: the gravitational acceleration, with the raw acceleration
      in lighter colors; the non-gravitational acceleration (its columns, or
      raw minus gravitational acceleration); the angular velocity.

    The columns of `load_imu()` (``time``, ``ax`` ... ``gz``) give the two
    panels; with ``load_imu(..., apply_filter=True)``, or after adding the
    output of an AHRS filter, e.g.
    ``df.join(pd.DataFrame(q, columns=["qw", "qx", "qy", "qz"]))``, the three.

    When the data has both gravitational acceleration columns and quaternions
    (as `load_imu(apply_filter=True)` returns), the gravitational and
    non-gravitational acceleration columns are plotted and the quaternions are
    not used.

    Quaternions are assumed to follow the conventions of this package (order
    given by their names, rotation from the sensor to the Earth frame, gravity
    reference ``(0, 0, 1)`` as with ``frame="NED"``).

    Parameters
    ----------
    data : pandas.DataFrame
        IMU signals (e.g. from `load_imu()`), possibly with AHRS outputs.
    sr : float, optional
        Sampling rate (Hz), used for the time axis when `data` has no ``time``
        column. Without either, a numeric index other than the default
        ``RangeIndex`` is used as time; otherwise samples are numbered from 0.
    tlim : (float, float), optional
        Time range to plot, in the units of the time axis.
    title : str, optional
        Title of the figure.
    colors : sequence of 3 colors
        Colors of the x, y and z axes.
    lighten : float, default=0.6
        How much lighter (mixed with white, between 0 and 1) the raw
        acceleration is drawn under the gravitational acceleration.
    figsize : (float, float), optional
        Size of the figure. Defaults to (10, 6) for 2 panels, (10, 8) for 3.
    show : bool, default=True
        Call `matplotlib.pyplot.show()`.

    Returns
    -------
    fig : matplotlib.figure.Figure
    axes : tuple of matplotlib.axes.Axes
        The 2 or 3 panels, from top to bottom.
    """
    if not isinstance(data, pd.DataFrame):
        raise TypeError("`data` must be a pandas DataFrame.")
    if len(colors) != 3:
        raise ValueError("`colors` must contain exactly 3 colors (x, y, z).")
    if not 0.0 <= lighten <= 1.0:
        raise ValueError("`lighten` must be between 0 and 1.")

    cols = find_imu_columns(data.columns)
    if cols["acc"] is None or cols["gyr"] is None:
        raise ValueError(
            "`data` must have 3-axis acceleration (e.g. ax, ay, az) and angular velocity "
            "(e.g. gx, gy, gz) columns."
        )

    # Time axis
    time_col = next((c for c in data.columns if _key(c) == "time"), None)
    if time_col is not None:
        t, xlabel = data[time_col].to_numpy(dtype=float), "Time (s)"
    elif sr is not None:
        t, xlabel = np.arange(len(data)) / float(sr), "Time (s)"
    elif not isinstance(data.index, pd.RangeIndex) and pd.api.types.is_numeric_dtype(data.index):
        t, xlabel = data.index.to_numpy(dtype=float), "Time (s)"
    else:
        t, xlabel = np.arange(len(data), dtype=float), "Sample"
    keep = np.ones(len(data), dtype=bool) if tlim is None else (t >= tlim[0]) & (t <= tlim[1])
    if not keep.any():
        raise ValueError("No sample in `tlim`.")
    t = t[keep]

    acc = data[cols["acc"]].to_numpy(dtype=float)[keep]
    gyr = data[cols["gyr"]].to_numpy(dtype=float)[keep]

    # Gravitational and non-gravitational acceleration, if available
    acc_g = None
    if cols["acc_g"] is not None:
        acc_g = data[cols["acc_g"]].to_numpy(dtype=float)[keep]
    elif cols["quat"] is not None:
        acc_g = gravity_in_sensor_frame(data[cols["quat"]].to_numpy(dtype=float)[keep])
    acc_ng = None
    if acc_g is not None:
        if cols["acc_ng"] is not None:
            acc_ng = data[cols["acc_ng"]].to_numpy(dtype=float)[keep]
        else:
            acc_ng = acc - acc_g

    def limit(*arrays):
        m = 1.05 * max(float(np.nanmax(np.abs(a))) for a in arrays)
        return m if m > 0 else 1.0

    n_panels = 2 if acc_g is None else 3
    if figsize is None:
        figsize = (10.0, 6.0) if n_panels == 2 else (10.0, 8.0)
    fig, axes = plt.subplots(n_panels, 1, sharex=True, figsize=figsize, facecolor="white")
    axes = tuple(axes)

    if acc_g is None:
        for j, axis in enumerate("xyz"):
            axes[0].plot(t, acc[:, j], color=colors[j], linewidth=1.0, label=axis)
        axes[0].set_ylim(-limit(acc), limit(acc))
        axes[0].set_ylabel("Acceleration (g)")
    else:
        for j, axis in enumerate("xyz"):
            axes[0].plot(t, acc[:, j], color=_lighten(colors[j], lighten), linewidth=1.0, label=f"{axis} (raw)")
        for j, axis in enumerate("xyz"):
            axes[0].plot(t, acc_g[:, j], color=colors[j], linewidth=1.2, label=f"{axis} (gravitational)")
        axes[0].set_ylim(-limit(acc, acc_g), limit(acc, acc_g))
        axes[0].set_ylabel("Gravitational acc. (g)")
        for j, axis in enumerate("xyz"):
            axes[1].plot(t, acc_ng[:, j], color=colors[j], linewidth=1.0, label=axis)
        axes[1].set_ylim(-limit(acc_ng), limit(acc_ng))
        axes[1].set_ylabel("Non-grav. acc. (g)")

    for j, axis in enumerate("xyz"):
        axes[-1].plot(t, gyr[:, j], color=colors[j], linewidth=1.0, label=axis)
    axes[-1].set_ylim(-limit(gyr), limit(gyr))
    axes[-1].set_ylabel("Angular velocity (deg/s)")
    axes[-1].set_xlabel(xlabel)

    for ax in axes:
        ax.grid(True, alpha=0.35)
        ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False)
    if title:
        axes[0].set_title(title)
    fig.tight_layout()
    if show:
        plt.show()
    return fig, axes
