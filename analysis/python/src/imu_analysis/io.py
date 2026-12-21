from __future__ import annotations

import math
import re
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ._utils import _format_natural_list
from .ahrs import ekf, gravity_in_sensor_frame, madgwick, mahony
from .preprocessing import subtract_offsets

# IMU header ----

def generic_header_reader(
    fname: str | Path,
    start_string: str,
    end_string: str,
    lmax: int = 50,
) -> dict[str, Any] | None:
    """Scan a text file for header lines strictly between `start_string` and `end_string`.

    Reads up to `lmax` lines total across both delimiter searches. Returns `None`
    if `start_string` is not found within `lmax` lines, or raises `RuntimeError` if
    `start_string` is found but `end_string` is not reached within `lmax` lines.
    """
    hc: list[str] = []
    rl = " "
    ln = 1
    hsf = False
    hef = False

    with Path(fname).open("r", encoding="utf-8") as con:
        while rl != start_string and ln <= lmax:
            line = con.readline()
            if not line:
                break
            rl = line.strip()
            if rl == start_string:
                hsf = True
            ln += 1

        if not hsf:
            print(f"Header start not found after reading {lmax} lines.")
            return None

        while rl != end_string and ln <= lmax:
            line = con.readline()
            if not line:
                break
            rl = line.strip()
            if rl == end_string:
                hef = True
            hc.append(rl)
            ln += 1

        if not hef:
            raise RuntimeError(f"Header end not found after reading {lmax} lines.")

    header_content = hc[:-1] if len(hc) > 1 else []
    return {
        "header_content": header_content,
        "header_end_line": ln - 1,
    }


def parse_imu_header(fname: str | Path) -> dict[str, Any] | None:
    """Parse IMU metadata between `HEADER START` and `HEADER END` into a standardized table."""
    header = generic_header_reader(fname, "HEADER START", "HEADER END")
    if header is None:
        return None

    rows: list[dict[str, str]] = []
    for raw_line in header["header_content"]:
        if ":" in raw_line:
            item, value = raw_line.split(":", 1)
            rows.append({"item": item.strip(), "value": value.strip()})

    hd = pd.DataFrame(rows, columns=["item", "value"])
    if hd.empty:
        return {
            "sensor_config": pd.DataFrame(columns=["item", "value", "unit"]),
            "header_end_line": header["header_end_line"],
        }

    def _select(pattern: str, flags: int = 0) -> pd.DataFrame:
        mask = hd["item"].str.contains(pattern, regex=True, flags=flags, na=False)
        return hd.loc[mask, ["item", "value"]].copy()

    parts: list[pd.DataFrame] = []

    dt = _select("date", flags=re.IGNORECASE)
    if not dt.empty:
        dt["unit"] = "YYY_MM_DD-HH_MM_SS"
        parts.append(dt)

    st = _select("type", flags=re.IGNORECASE)
    if not st.empty:
        st["unit"] = "NA"
        parts.append(st)

    it = _select("interface", flags=re.IGNORECASE)
    if not it.empty:
        it["unit"] = "NA"
        parts.append(it)

    sv = _select("version", flags=re.IGNORECASE)
    if not sv.empty:
        sv["unit"] = "NA"
        parts.append(sv)

    sr = _select("range")
    if not sr.empty:
        sr_match = sr["value"].str.extract(r"^[+][-]\s(\d+)\s?(.*)$")
        sr["value"] = pd.to_numeric(sr_match[0], errors="coerce")
        sr["unit"] = sr_match[1].fillna("")
        parts.append(sr)

    se = _select("encoding")
    if not se.empty:
        bits = pd.to_numeric(se["value"].str.extract(r"([0-9]+)")[0], errors="coerce")
        se["unit"] = se["value"]
        se["value"] = 2.0 ** (bits - 1.0)
        parts.append(se)

    fvg = _select("gyro filter", flags=re.IGNORECASE)
    if not fvg.empty:
        fvg_match = fvg["value"].str.extract(r"^(\d+\.?\d*?)Hz\s(\d+\.?\d+)ms$")
        if not fvg_match.isna().all().all():
            parts.append(
                pd.DataFrame({
                    "item": ["Gyro filter cutoff"] * len(fvg_match),
                    "value": fvg_match[0],
                    "unit": ["Hz"] * len(fvg_match),
                })
            )
            parts.append(
                pd.DataFrame({
                    "item": ["Gyro filter latency"] * len(fvg_match),
                    "value": fvg_match[1],
                    "unit": ["ms"] * len(fvg_match),
                })
            )

    fva = _select("acc filter", flags=re.IGNORECASE)
    if not fva.empty:
        fva_match = fva["value"].str.extract(r"^(\d+\.?\d*?)Hz\s(\d+\.?\d+)ms$")
        if not fva_match.isna().all().all():
            parts.append(
                pd.DataFrame({
                    "item": ["Acc filter cutoff"] * len(fva_match),
                    "value": fva_match[0],
                    "unit": ["Hz"] * len(fva_match),
                })
            )
            parts.append(
                pd.DataFrame({
                    "item": ["Acc filter latency"] * len(fva_match),
                    "value": fva_match[1],
                    "unit": ["ms"] * len(fva_match),
                })
            )

    sf = _select("freq")
    if not sf.empty:
        sf["value"] = pd.to_numeric(sf["value"].str.extract(r"([0-9]+)")[0], errors="coerce")
        sf["unit"] = "Hz"
        parts.append(sf)

    header_info = (
        pd.concat(parts, ignore_index=True)
        if parts
        else pd.DataFrame(columns=["item", "value", "unit"])
    )

    return {
        "sensor_config": header_info,
        "header_end_line": header["header_end_line"],
    }


# Axes inversion ----

def _coerce_3col_array(
    data: Sequence[float] | np.ndarray | pd.DataFrame,
) -> tuple[np.ndarray, list[str] | None, bool]:
    """Convert a 3-column DataFrame, 2D array, or 1D 3-vector into a float `(n, 3)` array."""
    was_1d = False
    columns: list[str] | None = None

    if isinstance(data, pd.DataFrame):
        columns = [str(c) for c in data.columns]
        arr = data.to_numpy(dtype=float)
    else:
        arr = np.asarray(data, dtype=float)
        if arr.ndim == 1:
            was_1d = True
            arr = arr.reshape(1, -1)

    if arr.ndim != 2 or arr.shape[1] != 3:
        raise ValueError("Expected input with 3 columns (shape `(n, 3)` or length-3 vector).")

    return arr, columns, was_1d


def _format_3col_output(
    arr: np.ndarray,
    columns: list[str] | None,
    was_1d: bool,
    *,
    return_dataframe: bool = False,
) -> np.ndarray | pd.DataFrame:
    """Format `(n, 3)` output back to a DataFrame, 1D vector, or 2D array."""
    if return_dataframe:
        return pd.DataFrame(arr, columns=columns)
    if was_1d:
        return arr.ravel()
    return arr


def rotate_V_CCW_about_z(
    m: Sequence[float] | np.ndarray | pd.DataFrame,
    angle: float,
    *,
    return_dataframe: bool = False,
) -> np.ndarray | pd.DataFrame:
    """Rotate 3D row vectors counter-clockwise by `angle` radians about the +Z axis.

    For column vectors, `R_z(angle)` rotates `(x, y)` counter-clockwise in the XY
    plane; for row vectors `v^T`, `v^T @ R_z(angle).T` applies the exact same rotation.
    """
    arr, columns, was_1d = _coerce_3col_array(m)

    c = math.cos(angle)
    s = math.sin(angle)
    rmat = np.array(
        [
            [c, -s, 0.0],
            [s, c, 0.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=float,
    )

    rotated = arr @ rmat.T
    return _format_3col_output(rotated, columns, was_1d, return_dataframe=return_dataframe)


def apply_invmatrix(
    M: Sequence[float] | np.ndarray | pd.DataFrame,
    invmat: Sequence[Sequence[float]] | np.ndarray,
    *,
    return_dataframe: bool = False,
) -> np.ndarray | pd.DataFrame:
    """Remap and sign-invert 3D sensor observations into a target reference frame.

    Computes `S[:, i] = sum_j invmat[i, j] * M[:, j]` for `i` in `0..2`
    (equivalently `M @ invmat.T`), matching the row-wise weight-and-sum logic in R.
    """
    arr, columns, was_1d = _coerce_3col_array(M)
    inv_arr = np.asarray(invmat, dtype=float)

    if inv_arr.shape != (3, 3):
        raise ValueError("`invmat` must have shape `(3, 3)`.")

    remapped = arr @ inv_arr.T
    return _format_3col_output(remapped, columns, was_1d, return_dataframe=return_dataframe)

# Load IMU data ----

# Settings of the attitude filters run by `load_imu(apply_filter=True)`: those
# of the walkthroughs (notebook 4), for head-mounted IMUs in rodents at 300 Hz.
FILTER_SETTINGS: dict[str, dict[str, Any]] = {
    "ekf": {"frame": "NED", "var_acc": 2e-3, "var_gyr": 0.75},
    "madgwick": {"gain": 0.033},
    "mahony": {"k_P": 1.0, "k_I": 0.3},
}
_FILTERS = {"ekf": ekf, "madgwick": madgwick, "mahony": mahony}


def load_imu(
    fname: str | Path,
    ra: float | None = None,
    rg: float | None = None,
    sf: float | None = None,
    remap: bool = True,
    verbose: bool = True,
    offsets: pd.DataFrame | None = None,
    apply_filter: bool = False,
    filter_type: str = "ekf",
) -> pd.DataFrame:
    """Load, preprocess, and optionally remap raw MPTek IMU ASCII data into a DataFrame.

    Ingests raw Inertial Measurement Unit (IMU) ASCII data acquired via MPTek
    software, parses optional header metadata, checks frame-counter continuity
    with gap interpolation, scales accelerometer and gyroscope channels to physical
    units, converts temperature to degrees Celsius, and optionally remaps
    sensor axes into a head-centered reference frame.

    Parameters
    ----------
    fname : str or Path
        Full file path to the raw IMU ASCII data file.
    ra : float, optional
        Full-scale accelerometer measurement range (±g). Defaults to ``2.0`` if
        omitted and no header provides it. Explicit values override header metadata.
    rg : float, optional
        Full-scale gyroscope measurement range (±deg/s). Defaults to ``1000.0`` if
        omitted and no header provides it. Explicit values override header metadata.
    sf : float, optional
        Sampling frequency (Hz). Defaults to ``300.0`` if omitted and no header
        provides it. Explicit values override header metadata.
    remap : bool, default=True
        If ``True``, applies a ``+pi/4`` (+45 deg) counter-clockwise rotation
        about the Z-axis followed by ``invmat`` to map sensor axes into the head
        anatomical reference frame (+x: anterior/nose, +y: lateral/left ear,
        +z: dorsal/upward).
    verbose : bool, default=True
        If ``True``, prints execution milestones, integrity alerts, and baseline
        diagnostics.
    offsets : pandas.DataFrame, optional
        Output of `compute_offsets()` for this IMU. If given, the offsets (and
        stretch factors) are subtracted with `subtract_offsets()` after scaling
        and before the reference frame alignment, i.e. in the sensor's own axes,
        in which `compute_offsets()` computes them.
    apply_filter : bool, default=False
        If ``True``, estimates the attitude of the IMU after the offset
        correction and the reference frame alignment, with the filter chosen by
        `filter_type`, and adds:

        - the quaternions, ``qw, qx, qy, qz`` (rotation from the IMU to the
          Earth frame; gravity reference ``(0, 0, 1)``);
        - the gravitational acceleration, ``ax_G, ay_G, az_G`` (g): gravity in
          the axes of the IMU, from `gravity_in_sensor_frame()`, which gives
          the tilt of the head;
        - the non-gravitational (residual) acceleration, ``ax_R, ay_R, az_R``
          (g): the measured acceleration minus the gravitational acceleration.

        `plot_imu()` then shows them in three panels. Subtract the gyroscope
        offsets first (`offsets`): otherwise the attitude drifts, except with
        the Mahony filter, which estimates them.
    filter_type : {"ekf", "madgwick", "mahony"}, default="ekf"
        Attitude filter used when `apply_filter` is ``True``: `ekf()`,
        `madgwick()` or `mahony()`, with the settings of the walkthroughs
        (`FILTER_SETTINGS`). For other settings, run the filter yourself on
        the output of `load_imu()` (see notebook 4).

    Returns
    -------
    pd.DataFrame
        Time-indexed DataFrame starting at ``time = 0.0`` with step ``1.0 / sf``
        and columns ``["time", "ax", "ay", "az", "gx", "gy", "gz", "temp"]``,
        followed, if `apply_filter` is ``True``, by ``["qw", "qx", "qy", "qz",
        "ax_G", "ay_G", "az_G", "ax_R", "ay_R", "az_R"]``.

    Examples
    --------
    >>> imu = load_imu("recording.txt", offsets=offsets, apply_filter=True)  # doctest: +SKIP
    >>> plot_imu(imu, tlim=(0, 60))  # doctest: +SKIP
    """
    # ---------------------------------------------------------------------- #
    # 1. Parameter Initialization
    # ---------------------------------------------------------------------- #
    if verbose:
        print("\n=== Parameter Initialization ===")

    default_ra = 2.0
    default_rg = 1000.0
    default_sf = 300.0

    missing_ra = ra is None
    missing_rg = rg is None
    missing_sf = sf is None

    ra_val = default_ra if missing_ra else float(ra)
    rg_val = default_rg if missing_rg else float(rg)
    sf_val = default_sf if missing_sf else float(sf)

    if not missing_ra:
        print(f"Forcing accelerometer range to +-{ra_val} g.")
    if not missing_rg:
        print(f"Forcing gyroscope range to +-{rg_val} deg/s.")
    if not missing_sf:
        print(f"Forcing sampling frequency to {sf_val} Hz.")

    if apply_filter and filter_type not in _FILTERS:
        raise ValueError(f"`filter_type` must be \"ekf\", \"madgwick\" or \"mahony\", not {filter_type!r}.")

    file_path = Path(fname)
    if not file_path.exists():
        raise FileNotFoundError(f"{file_path.name} not found.")

    acc_cols = ["ax", "ay", "az"]
    gyr_cols = ["gx", "gy", "gz"]

    # Transformation matrix mapping sensor frame to head anatomical frame:
    # +x: anterior/nose, +y: lateral/left ear, +z: dorsal/upward
    invmat = np.array(
        [
            [1.0, 0.0, 0.0],
            [0.0, -1.0, 0.0],
            [0.0, 0.0, -1.0],
        ],
        dtype=float,
    )

    # ---------------------------------------------------------------------- #
    # 2. IMU Header Parsing
    # ---------------------------------------------------------------------- #
    if verbose:
        print("\n=== IMU Heading Parsing ===")

    header = parse_imu_header(file_path)
    cfg: pd.DataFrame | None = None
    if header is None:
        warnings.warn(
            f"Could not find/read a header for file: {file_path.name}",
            UserWarning,
            stacklevel=2,
        )
        if not missing_ra or not missing_rg or not missing_sf:
            print("Will use value(s) provided as args.")
        else:
            print("Will use default values.")
        print("Worth checking if this is correct!")
    else:
        cfg = header["sensor_config"]

    # ---------------------------------------------------------------------- #
    # 3. Raw Data Importation
    # ---------------------------------------------------------------------- #
    if verbose:
        print("\n=== Raw Data Importation ===")

    skip_rows = int(header["header_end_line"]) if header is not None else 0
    raw_df = pd.read_csv(
        file_path,
        sep=r"\s+",
        header=None,
        skiprows=skip_rows,
        engine="python",
    )
    raw_df.columns = [f"V{i + 1}" for i in range(raw_df.shape[1])]

    # ---------------------------------------------------------------------- #
    # 4. Frame Loss Detection & Gap Interpolation
    # ---------------------------------------------------------------------- #
    if verbose:
        print("\n=== Data Integrity Check ===")

    frame_counter = raw_df["V1"].to_numpy()
    dfc = np.diff(frame_counter)
    udfc = np.unique(dfc)

    if len(udfc) > 1:
        nlost = int(np.sum(dfc - 1))
        nframes = len(raw_df)
        bad_steps = udfc[udfc != 1]
        loss_pct = round(100.0 * nlost / nframes, 3)
        warnings.warn(
            f"Gaps detected in frame counter. Unreceived sample step sizes: "
            f"{_format_natural_list(bad_steps)} frames.\n"
            f"Missed {nlost}/{nframes} frames ({loss_pct}% loss).",
            UserWarning,
            stacklevel=2,
        )
        print("Interpolating missing frames.")

        full_counter = np.arange(frame_counter[0], frame_counter[-1] + 1, step=1)
        existing_set = set(frame_counter.tolist())
        mcv = np.array(
            [c for c in full_counter if c not in existing_set],
            dtype=frame_counter.dtype,
        )

        missing_df = pd.DataFrame(np.nan, index=range(len(mcv)), columns=raw_df.columns)
        missing_df["V1"] = mcv

        raw_df = (
            pd.concat([raw_df, missing_df], ignore_index=True)
            .sort_values("V1", kind="mergesort")
            .reset_index(drop=True)
        )

        mcv_set = set(mcv.tolist())
        w = raw_df.index[raw_df["V1"].isin(mcv_set)].to_numpy()
        x_vals = raw_df["V1"].to_numpy(dtype=float)

        # Linearly interpolate sensor columns V2..V11 across missing frames
        interp_cols = [f"V{i}" for i in range(2, 12) if f"V{i}" in raw_df.columns]
        for col in interp_cols:
            y_vals = raw_df[col].to_numpy(dtype=float)
            valid = ~np.isnan(y_vals)
            if np.any(valid):
                raw_df.loc[w, col] = np.interp(x_vals[w], x_vals[valid], y_vals[valid])

        # Zero-order hold for digital/sync columns V12..V19
        zoh_cols = [f"V{i}" for i in range(12, 20) if f"V{i}" in raw_df.columns]
        if zoh_cols:
            for idx in w:
                if idx > 0:
                    raw_df.loc[idx, zoh_cols] = raw_df.loc[idx - 1, zoh_cols]

    # ---------------------------------------------------------------------- #
    # 5. Channel Subsetting
    # ---------------------------------------------------------------------- #
    if verbose:
        print("\n=== Channel Subsetting ===")
        print("Extracting Acc/Gyr/Temp channels and dropping frame counter.")

    # R columns 2:8 (0-based indices 1:8): ax, ay, az, gx, gy, gz, raw temp
    sub_df = raw_df.iloc[:, 1:8].copy()

    # ---------------------------------------------------------------------- #
    # 6. Physical Unit Scaling (LSB -> Real Units)
    # ---------------------------------------------------------------------- #
    if verbose:
        print("\n=== Physical Unit Scaling ===")

    if cfg is not None and not cfg.empty:
        if missing_ra:
            ra_rows = cfg.loc[cfg["item"] == "Acc range", "value"]
            if not ra_rows.empty and pd.notna(ra_rows.iloc[0]):
                ra_val = float(ra_rows.iloc[0])
        if missing_rg:
            rg_rows = cfg.loc[cfg["item"] == "Gyr range", "value"]
            if not rg_rows.empty and pd.notna(rg_rows.iloc[0]):
                rg_val = float(rg_rows.iloc[0])

        ae_rows = cfg.loc[cfg["item"] == "Acc encoding", "value"]
        ge_rows = cfg.loc[cfg["item"] == "Gyr encoding", "value"]
        ae = (
            float(ae_rows.iloc[0])
            if not ae_rows.empty and pd.notna(ae_rows.iloc[0])
            else float(2**15)
        )
        ge = (
            float(ge_rows.iloc[0])
            if not ge_rows.empty and pd.notna(ge_rows.iloc[0])
            else float(2**15)
        )

        if missing_sf:
            freq_mask = (
                cfg["item"].astype(str).str.contains(r"^.*freq.*$", regex=True, na=False)
            )
            freq_rows = cfg.loc[freq_mask, "value"]
            if freq_rows.empty or pd.isna(freq_rows.iloc[0]):
                raise ValueError("Acquisition frequency missing from header.")
            sf_val = float(freq_rows.iloc[0])
    else:
        ae = float(2**15)
        ge = float(2**15)

    print(f"Accelerometer full scale: ±{ra_val:g} g")
    print(f"Gyroscope full scale:     ±{rg_val:g} deg/s")
    print(f"Sampling frequency:       {sf_val:g} Hz")

    scale_factors = np.array(
        [ra_val / ae] * 3 + [rg_val / ge] * 3 + [1.0],
        dtype=float,
    )
    scaled_arr = sub_df.to_numpy(dtype=float) * scale_factors
    data = pd.DataFrame(scaled_arr, columns=[*acc_cols, *gyr_cols, "temp"])

    # ---------------------------------------------------------------------- #
    # 7. Diagnostic Logging & Unit Conversions
    # ---------------------------------------------------------------------- #
    if verbose:
        print("\n=== Diagnostic Logging & Unit Conversions ===")

    acc_norm = np.sqrt(np.sum(data[acc_cols].to_numpy(dtype=float) ** 2, axis=1))
    gyr_sd = np.std(data[gyr_cols].to_numpy(dtype=float), axis=0, ddof=1)

    print(f"Median total acceleration vector norm: {round(float(np.median(acc_norm)), 2)} g")
    print(
        f"Gyroscope baseline SD (X, Y, Z):      "
        f"{_format_natural_list(np.round(gyr_sd, 2))} deg/s"
    )

    # T (°C) = (Raw_Temp / Sensitivity) + Room_Temp_Offset
    data["temp"] = data["temp"] / 333.87 + 21.0

    # ---------------------------------------------------------------------- #
    # 8. Offset Correction & Reference Frame Alignment (Optional)
    # ---------------------------------------------------------------------- #
    # Offsets are computed in the sensor's own axes: subtract them before remapping
    if offsets is not None:
        if verbose:
            print("\n=== Offset Correction ===")
        data = subtract_offsets(data, offsets, col_acc=acc_cols, col_gyr=gyr_cols)

    if remap:
        if verbose:
            print("\n=== Reference Frame Alignment ===")

        acc_rot = rotate_V_CCW_about_z(data[acc_cols], math.pi / 4.0)
        gyr_rot = rotate_V_CCW_about_z(data[gyr_cols], math.pi / 4.0)

        data[acc_cols] = apply_invmatrix(acc_rot, invmat)
        data[gyr_cols] = apply_invmatrix(gyr_rot, invmat)

    # ---------------------------------------------------------------------- #
    # 9. Attitude Estimation (Optional)
    # ---------------------------------------------------------------------- #
    if apply_filter:
        if verbose:
            print(f"\n=== Attitude Estimation ({filter_type}) ===")
        if offsets is None and filter_type != "mahony":
            warnings.warn(
                "Attitude estimated without subtracting the gyroscope offsets (`offsets` is None): "
                "it drifts with the offsets. Pass the output of `compute_offsets()`, or use "
                'filter_type="mahony", which estimates them.',
                stacklevel=2,
            )
        gyr = np.radians(data[gyr_cols].to_numpy(dtype=float))  # deg/s -> rad/s
        acc = data[acc_cols].to_numpy(dtype=float)
        q = _FILTERS[filter_type](gyr, acc, frequency=sf_val, **FILTER_SETTINGS[filter_type])
        data[["qw", "qx", "qy", "qz"]] = q
        acc_g = gravity_in_sensor_frame(q)  # gravitational acceleration, in g
        data[["ax_G", "ay_G", "az_G"]] = acc_g
        data[["ax_R", "ay_R", "az_R"]] = acc - acc_g  # non-gravitational (residual) acceleration, in g

    # ---------------------------------------------------------------------- #
    # 10. Final Formatting & Time Series Output
    # ---------------------------------------------------------------------- #
    if verbose:
        print("\n=== Final Formatting ===")

    data.insert(0, "time", np.arange(len(data), dtype=float) / sf_val)
    return data
