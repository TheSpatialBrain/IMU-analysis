"""Utilities for the IMU calibration workshop (Numba-accelerated kernels)."""

from importlib.metadata import PackageNotFoundError, version

from .utilities import find_block_bounds, find_blocks

try:
    __version__ = version("imu-calibration-python")
except PackageNotFoundError:
    __version__ = "0.0.0"

__all__ = [
    "__version__",
    "find_block_bounds",
    "find_blocks",
]