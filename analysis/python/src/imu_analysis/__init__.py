"""IMU analysis tools: data loading, calibration, rotations and block detection.

Modules
-------
imu_analysis.io           Load IMU recordings (`load_imu`), parse headers, plot data.
imu_analysis.calibration  Gyroscope and accelerometer offsets (`compute_offsets`,
                          `fit_acc_calibration`).
imu_analysis.rotations    Pitch-roll poses on a Fibonacci sphere and their plots.
imu_analysis.blocks       Contiguous-block detection (`find_blocks`).
"""

from importlib.metadata import PackageNotFoundError, version

from .blocks import find_block_bounds, find_blocks
from .calibration import compute_offsets, fit_acc_calibration
from .io import load_imu, parse_imu_header, plot_imu
from .rotations import generate_pitch_roll_poses

try:
    __version__ = version("imu-analysis-python")
except PackageNotFoundError:
    __version__ = "0.0.0"

__all__ = [
    "__version__",
    "compute_offsets",
    "find_block_bounds",
    "find_blocks",
    "fit_acc_calibration",
    "generate_pitch_roll_poses",
    "load_imu",
    "parse_imu_header",
    "plot_imu",
]
