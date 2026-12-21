"""IMU analysis tools: data loading, calibration, preprocessing, rotations, block detection and attitude filters.

Modules
-------
imu_analysis.io           Load IMU recordings (`load_imu`), parse headers, plot data.
imu_analysis.calibration  Gyroscope and accelerometer offsets (`compute_offsets`,
                          `fit_acc_calibration`).
imu_analysis.preprocessing  Offset correction (`subtract_offsets`), interpolation of saturated
                          samples (`interpolate_saturated`).
imu_analysis.plotting     Plots of IMU signals and AHRS outputs (`plot_imu_ahrs`).
imu_analysis.rotations    Pitch-roll poses on a Fibonacci sphere and their plots.
imu_analysis.blocks       Contiguous-block detection (`find_blocks`).
imu_analysis.ahrs         Attitude filters accelerated with Numba (`madgwick`, `mahony`,
                          `ekf`), ported from the `ahrs` package.
"""

from importlib.metadata import PackageNotFoundError, version

from .ahrs import acc2q, ekf, gravity_in_sensor_frame, madgwick, mahony
from .blocks import find_block_bounds, find_blocks
from .calibration import compute_offsets, fit_acc_calibration
from .io import load_imu, parse_imu_header, plot_imu
from .plotting import find_imu_columns, plot_imu_ahrs
from .preprocessing import interpolate_saturated, subtract_offsets
from .rotations import generate_pitch_roll_poses

try:
    __version__ = version("imu-analysis-python")
except PackageNotFoundError:
    __version__ = "0.0.0"

__all__ = [
    "__version__",
    "acc2q",
    "compute_offsets",
    "ekf",
    "find_block_bounds",
    "find_blocks",
    "find_imu_columns",
    "fit_acc_calibration",
    "generate_pitch_roll_poses",
    "gravity_in_sensor_frame",
    "interpolate_saturated",
    "load_imu",
    "madgwick",
    "mahony",
    "parse_imu_header",
    "plot_imu",
    "plot_imu_ahrs",
    "subtract_offsets",
]
