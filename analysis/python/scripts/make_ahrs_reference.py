"""Generate the shared reference outputs for the attitude filters (Python and R tests).

Writes two gzipped CSV files to analysis/R/tests/testthat/fixtures/:

- ahrs_reference_simulated.csv.gz: 600 samples simulated with ahrs.Sensors
  (fixed seed), 300 Hz.
- ahrs_reference_recorded.csv.gz: 600 samples (2 s, during head rotation) of
  data/calibration_data.txt, gyroscope converted to rad/s.

Columns: inputs (gx, gy, gz in rad/s; ax, ay, az), then the quaternions
(w, x, y, z) computed by ahrs 0.4.0 for each test case, the gyroscope bias
history of Mahony (computed by imu_analysis.ahrs, whose final value is checked
against ahrs here), and the gravity direction from the Madgwick quaternions.

Both the Python tests (tests/test_ahrs_reference.py) and the R tests
(analysis/R/tests/testthat/test-ahrs.R) compare their filters with these files.

Run from analysis/python (needs the dev dependency ahrs==0.4.0):

    uv run python scripts/make_ahrs_reference.py
"""

import contextlib
import io
import warnings
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

from imu_analysis.ahrs import gravity_in_sensor_frame, mahony
from imu_analysis.io import load_imu

FREQ = 300.0
N_SAMPLES = 600
RECORDED_START = 76004  # t = 253.3 s, mean angular speed about 128 deg/s
B0 = np.array([0.01, -0.02, 0.005])

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "analysis" / "R" / "tests" / "testthat" / "fixtures"

# Test cases: name, ahrs class name, keyword arguments (same names in ahrs, Python and R)
CASES = [
    ("madgwick_default", "Madgwick", {}),
    ("madgwick_gain", "Madgwick", {"gain": 0.1}),
    ("mahony_default", "Mahony", {}),
    ("mahony_gains_bias", "Mahony", {"k_P": 0.5, "k_I": 0.1, "b0": B0}),
    ("ekf_default", "EKF", {}),
    ("ekf_noises", "EKF", {"var_gyr": 0.01, "var_acc": 0.1}),
    ("ekf_enu", "EKF", {"frame": "ENU"}),
]


def simulated() -> tuple[np.ndarray, np.ndarray]:
    import ahrs

    sensors = ahrs.Sensors(num_samples=N_SAMPLES, freq=FREQ, rng=np.random.default_rng(0))
    return np.asarray(sensors.gyroscopes, float), np.asarray(sensors.accelerometers, float)


def recorded() -> tuple[np.ndarray, np.ndarray]:
    with contextlib.redirect_stdout(io.StringIO()), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        data = load_imu(ROOT / "data" / "calibration_data.txt", remap=False, verbose=False)
    data = data.iloc[RECORDED_START : RECORDED_START + N_SAMPLES]
    return np.radians(data[["gx", "gy", "gz"]].to_numpy(float)), data[["ax", "ay", "az"]].to_numpy(float)


def reference_table(gyr: np.ndarray, acc: np.ndarray) -> pd.DataFrame:
    from ahrs import filters

    columns = {"gx": gyr[:, 0], "gy": gyr[:, 1], "gz": gyr[:, 2], "ax": acc[:, 0], "ay": acc[:, 1], "az": acc[:, 2]}
    for name, ahrs_name, kwargs in CASES:
        ahrs_kwargs = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in kwargs.items()}
        reference = getattr(filters, ahrs_name)(gyr=gyr, acc=acc, frequency=FREQ, **ahrs_kwargs)
        for i, comp in enumerate("wxyz"):
            columns[f"{name}.{comp}"] = reference.Q[:, i]
        if ahrs_name == "Mahony":
            # Bias history from the validated Python port; its final value must equal ahrs's.
            Q, bias = mahony(gyr, acc, FREQ, return_bias=True, **kwargs)
            assert np.abs(Q - reference.Q).max() < 1e-10, name
            assert np.abs(bias[-1] - reference.b).max() < 1e-12, name
            for i, comp in enumerate("xyz"):
                columns[f"{name}.bias_{comp}"] = bias[:, i]
    gravity = gravity_in_sensor_frame(np.column_stack([columns[f"madgwick_default.{c}"] for c in "wxyz"]))
    for i, comp in enumerate("xyz"):
        columns[f"gravity_madgwick_default.{comp}"] = gravity[:, i]
    return pd.DataFrame(columns)


def main() -> None:
    assert version("ahrs") == "0.4.0", "reference outputs are defined with ahrs 0.4.0"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for label, loader in [("simulated", simulated), ("recorded", recorded)]:
        table = reference_table(*loader())
        path = OUT_DIR / f"ahrs_reference_{label}.csv.gz"
        table.to_csv(path, index=False, float_format="%.17g", compression={"method": "gzip", "mtime": 0})
        print(f"Wrote {path.relative_to(ROOT)} ({len(table)} samples, {table.shape[1]} columns)")


if __name__ == "__main__":
    main()
