# IMU-analysis

<img src="pictures/logo.png" alt="IMU-analysis logo" align="right" height="150">

Tools to calibrate and analyse data from inertial measurement units (IMUs; accelerometer, gyroscope and magnetometer). The repository covers:

- **IMU calibration**
  - **Two-motor rig:** CAD files (SolidWorks parts and assemblies, STL files for 3D printing) of a motorized rig that holds the IMU in a sequence of known orientations.
  - **Calibration poses:** code that spreads the calibration orientations evenly over the sphere (Fibonacci lattice) and computes the pitch-roll angle pair the two motors need for each.
  - **Offsets:** code that detects the immobility periods of a calibration recording, then estimates the gyroscope offsets (biases) and the accelerometer offsets, optionally with one scale (stretch) factor per axis.
- **AHRS filters:** attitude (orientation and tilt) estimation from gyroscope and accelerometer data with the Madgwick, Mahony (with gyroscope bias tracking) and extended Kalman (EKF) filters, ported from the [`ahrs`](https://github.com/Mayitzin/ahrs) Python package (version 0.4.0) and compiled for speed.
- **Example dataset:** a calibration recording of an MPU9250 IMU (300 Hz, about 5.5 minutes) used throughout the walkthroughs and tests.
- **Documentation:** the mathematical framework and step-by-step guides, from acquiring a calibration recording to computing offsets.

## 1. Two parallel implementations: R and Python

The analysis code exists twice, with the same functions and defaults:

| | Python | R |
|---|---|---|
| Location | [`analysis/python`](analysis/python) | [`analysis/R`](analysis/R) |
| Package | `imu_analysis` | `imuAnalysis` |
| Walkthroughs | Jupyter notebooks (`notebooks/`) | Markdown files (`markdowns/`) |
| Compiled code | Numba (no compiler needed) | C++ via Rcpp (needs a compiler) |
| Environment | `uv` (`pyproject.toml`, `uv.lock`) | `renv` (`renv.lock`) |
| Installation | [Python README](analysis/python/README.md) | [R README](analysis/R/README.md) |
| Tests | `uv run pytest` | `testthat::test_local()` |

The main functions are the same in both packages: `load_imu()` (read a recording), `generate_pitch_roll_poses()` (calibration poses), `compute_offsets()` and `subtract_offsets()` (gyroscope and accelerometer offsets), `interpolate_saturated()` (saturated samples), and `madgwick()`, `mahony()`, `ekf()` with `gravity_in_sensor_frame()` (AHRS filters), and `plot_imu()` / `plot_imu_dg()` (signals and AHRS outputs). The two packages give the same results: their AHRS filters are tested against the same reference outputs and agree to floating-point precision, and their offsets agree to about four decimal places (the immobility detection uses slightly different density estimates in R and Python).

Both packages also plot 3D directions (head tilt, heading) on the sphere: sphere maps (`sphere_map()`, `plot_sphere_map()`), spherical histograms (`SphereTriangulation` in Python, `sphere_triangulation()` in R, and `plot_spherical_histogram()`) and 3D views, adapted from [angle_visualization](https://github.com/rfayat/angle_visualization); their projections, triangulations and histograms are tested against the same reference outputs. In R, the 3D views are static (base graphics) or interactive with the optional `rgl` package.

The walkthroughs follow the same four steps in both languages:

1. Generating pitch-roll angle pairs for the calibration poses.
2. Loading IMU data.
3. Computing offsets.
4. Running AHRS filters.

A fifth walkthrough, *Visualizing orientations on the sphere*, shows the sphere maps, spherical histograms and 3D views.

## 2. Getting started

### 2.1 Run code in this repository

1. Download the repository: on the [GitHub page](https://github.com/TheSpatialBrain/IMU-analysis), click **<> Code** > **Download ZIP** and extract it (or clone it with Git).
2. Choose a language and follow its installation guide: [Python](analysis/python/README.md) or [R](analysis/R/README.md).
3. Read the documentation in [`docs/`](docs) and work through the [notebooks](analysis/python/notebooks) (Python) or [markdowns](analysis/R/markdowns) (R) in order.

### 2.2 Using the packages in your own projects

Neither package is on PyPI or CRAN: install them from this GitHub repository into your own project. You do not need to download the repository for that.

- **Python:**
  ```bash
  uv add "imu-analysis-python @ git+https://github.com/TheSpatialBrain/IMU-analysis#subdirectory=analysis/python"
  ```
  Then `import imu_analysis` in your code. For `pip`, installing without Git, pinning a version or updating, see [section 7 of the Python guide](analysis/python/README.md#7-using-imu_analysis-in-your-own-python-project).
- **R** (needs a C++ compiler, see [prerequisites](analysis/R/README.md#1-prerequisites)):
  ```r
  pak::pak("TheSpatialBrain/IMU-analysis/analysis/R")
  ```
  Then `library(imuAnalysis)`. For `remotes`, `renv`, pinning a version or updating, see [section 7 of the R guide](analysis/R/README.md#7-using-imuanalysis-in-your-own-r-project).

## 3. Documentation

- [IMU acquisition systems and suppliers for rodents](docs/0_IMU_systems_availability.md)
- [Two-axis IMU calibration: mathematical framework](docs/1_math_framework.md)
- [Generating an IMU calibration recording for offset computation](docs/2_acquiring_IMU_calibration_data.md)
- [Reading IMU data](docs/3_reading_IMU_data.md)
- [Computing offsets](docs/4_computing_offsets.md)
- [Estimating tilt](docs/5_tilt_estimation.md)

The functions are also documented in the packages themselves: Python docstrings (e.g. `help(imu_analysis.compute_offsets)`) and R help pages (e.g. `?compute_offsets`).


## 4. Repository organization

```
IMU-analysis/
├── README.md                      # this file
├── LICENSE                        # MIT license
├── data/
│   ├── calibration_data.txt       # example calibration recording (MPU9250, 300 Hz)
│   └── example_imu.csv            # example head-mounted IMU recording (10 min from DISSeCT, 300 Hz)
├── docs/                          # documentation
│   ├── 1_math_framework.md
│   ├── 2_acquiring_IMU_calibration_data.md
│   ├── 3_reading_IMU_data.md
│   ├── 4_computing_offsets.md
│   └── 5_tilt_estimation.md
├── pictures/                      # figures used in the documentation
├── rig/                           # two-motor calibration rig
│   ├── README.md
│   ├── LICENSE
│   └── CAD/
│       ├── SLDASM/                # SolidWorks assemblies (incl. stepper motor)
│       ├── SLDPRT/                # SolidWorks parts (custom adapters, IMU fixation, hardware)
│       └── STL/                   # stepper motor adapters, for 3D printing
└── analysis/
    ├── python/                    # Python implementation
    │   ├── README.md              # installation and usage
    │   ├── pyproject.toml, uv.lock
    │   ├── src/imu_analysis/      # the package
    │   │   ├── io.py              # load_imu(), header parsing
    │   │   ├── calibration.py     # compute_offsets(), fit_acc_calibration()
    │   │   ├── rotations.py       # calibration poses on a Fibonacci sphere
    │   │   ├── preprocessing.py   # subtract_offsets(), interpolate_saturated()
    │   │   ├── blocks.py          # find_blocks() (contiguous-block detection)
    │   │   ├── ahrs.py            # madgwick(), mahony(), ekf() (Numba)
    │   │   ├── plotting.py        # plot_imu(): IMU signals and AHRS outputs
    │   │   ├── sphere.py          # directions on the sphere: map projection, angles, histograms
    │   │   └── sphere_plotting.py # sphere maps, spherical histograms, 3D plots
    │   ├── notebooks/             # walkthroughs 1-5 (Jupyter)
    │   ├── THIRD_PARTY_LICENSES.md
    │   ├── scripts/               # check_setup.py, make_ahrs_reference.py
    │   └── tests/                 # pytest tests
    └── R/                         # R implementation
        ├── README.md              # installation and usage
        ├── DESCRIPTION, NAMESPACE, LICENSE, renv.lock, R.Rproj
        ├── R/                     # package functions
        │   ├── io.R               # load_imu(), header parsing
        │   ├── calibration.R      # compute_offsets(), fit_acc_calibration()
        │   ├── rotations.R        # calibration poses on a Fibonacci sphere
        │   ├── preprocessing.R    # subtract_offsets(), interpolate_saturated()
        │   ├── blocks.R           # find_blocks()
        │   ├── ahrs.R             # madgwick(), mahony(), ekf()
        │   ├── plotting.R         # plot_imu_dg(): IMU signals and AHRS outputs
        │   ├── sphere.R           # directions on the sphere: map projection, angles, histograms
        │   ├── sphere_plotting.R  # sphere maps, spherical histograms, 3D plots (base or rgl)
        │   └── utilities.R        # header reader and helpers
        ├── src/ahrs.cpp           # C++ attitude filters (Rcpp)
        ├── man/                   # help pages (generated by roxygen2)
        ├── markdowns/             # walkthroughs 1-5 (Markdown)
        ├── tests/testthat/        # tests and shared reference outputs (fixtures/)
        └── dev/sync_project.R     # maintainer script (documentation, renv)
```

## 5. License

This repository is released under the [MIT License](LICENSE); the rig's CAD files ([`rig/LICENSE`](rig/LICENSE)) and the R package ([`analysis/R/LICENSE.md`](analysis/R/LICENSE.md)) are MIT-licensed too. The AHRS filters are derived from the [`ahrs`](https://github.com/Mayitzin/ahrs) package by Mario García (MIT License); its license notice is included in `analysis/python/src/imu_analysis/ahrs.py` and `analysis/R/src/ahrs.cpp`. The sphere plots are adapted from [angle_visualization](https://github.com/rfayat/angle_visualization) and [DISSeCT](https://github.com/rfayat/DISSeCT) by Romain Fayat (MIT License): see `analysis/python/THIRD_PARTY_LICENSES.md` and `analysis/R/inst/THIRD_PARTY_LICENSES.md`.
