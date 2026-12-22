"""IMU analysis tools: data loading, calibration, preprocessing, rotations, block detection and attitude filters.

Modules
-------
imu_analysis.io           Load IMU recordings (`load_imu`), parse headers.
imu_analysis.calibration  Gyroscope and accelerometer offsets (`compute_offsets`,
                          `fit_acc_calibration`).
imu_analysis.preprocessing  Offset correction (`subtract_offsets`), interpolation of saturated
                          samples (`interpolate_saturated`).
imu_analysis.plotting     Plots of IMU signals and AHRS outputs (`plot_imu`).
imu_analysis.rotations    Pitch-roll poses on a Fibonacci sphere and their plots.
imu_analysis.sphere       Directions on the unit sphere: coordinates, equal-area map
                          projection (`laea_project`), angles (`angle_between`,
                          `heading_vector`), spherical histograms (`SphereTriangulation`).
imu_analysis.sphere_plotting  Sphere maps (`sphere_map`, `plot_sphere_map`, ...,
                          `plot_spherical_histogram`) and 3D plots (`plot_sphere_3d`, ...).
imu_analysis.blocks       Contiguous-block detection (`find_blocks`).
imu_analysis.ahrs         Attitude filters accelerated with Numba (`madgwick`, `mahony`,
                          `ekf`), ported from the `ahrs` package.
"""

from importlib.metadata import PackageNotFoundError, version

from .ahrs import acc2q, ekf, gravity_in_sensor_frame, madgwick, mahony
from .blocks import find_block_bounds, find_blocks
from .calibration import compute_offsets, fit_acc_calibration
from .io import load_imu, parse_imu_header
from .plotting import find_imu_columns, plot_imu
from .preprocessing import interpolate_saturated, subtract_offsets
from .rotations import fibonacci_sphere, generate_pitch_roll_poses
from .sphere import (
    SphereTriangulation,
    angle_between,
    cartesian_to_latitude_longitude,
    cartesian_to_polar,
    heading_vector,
    laea_inverse,
    laea_project,
    latitude_longitude_to_cartesian,
)
from .sphere_plotting import (
    fill_sphere_map_faces,
    plot_arrow_3d,
    plot_faces_3d,
    plot_gradient,
    plot_quaternion_3d,
    plot_sphere_3d,
    plot_sphere_map,
    plot_sphere_map_gradient,
    plot_spherical_histogram,
    plot_xyz_3d,
    scatter_sphere_map,
    set_axes_equal_3d,
    sphere_map,
)

try:
    __version__ = version("imu-analysis-python")
except PackageNotFoundError:
    __version__ = "0.0.0"

__all__ = [
    "SphereTriangulation",
    "__version__",
    "acc2q",
    "angle_between",
    "cartesian_to_latitude_longitude",
    "cartesian_to_polar",
    "compute_offsets",
    "ekf",
    "fibonacci_sphere",
    "fill_sphere_map_faces",
    "find_block_bounds",
    "find_blocks",
    "find_imu_columns",
    "fit_acc_calibration",
    "generate_pitch_roll_poses",
    "gravity_in_sensor_frame",
    "heading_vector",
    "interpolate_saturated",
    "laea_inverse",
    "laea_project",
    "latitude_longitude_to_cartesian",
    "load_imu",
    "madgwick",
    "mahony",
    "parse_imu_header",
    "plot_arrow_3d",
    "plot_faces_3d",
    "plot_gradient",
    "plot_imu",
    "plot_quaternion_3d",
    "plot_sphere_3d",
    "plot_sphere_map",
    "plot_sphere_map_gradient",
    "plot_spherical_histogram",
    "plot_xyz_3d",
    "scatter_sphere_map",
    "set_axes_equal_3d",
    "sphere_map",
    "subtract_offsets",
]
