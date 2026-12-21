# imuAnalysis (R): installation instructions

`analysis/R` is an R package, **imuAnalysis**, with functions to load IMU recordings (`load_imu()`), compute calibration offsets (`compute_offsets()`), generate calibration poses (`generate_pitch_roll_poses()`) and estimate orientation (tilt) with the Madgwick, Mahony and EKF filters (`madgwick()`, `mahony()`, `ekf()`, written in C++). The walkthroughs in `markdowns/` use it.

Installing takes four steps: install R, get the repository, restore the packages it depends on with `renv`, then install `imuAnalysis` itself.

## 1. Prerequisites

Install **R** (4.6 or later recommended; the project was set up with R 4.6.2), an editor (**RStudio** or **Positron**), and a **C++ compiler**: `imuAnalysis` contains C++ code (the attitude filters) that is compiled when the package is installed.

* **Windows**
  * Install **R** from [CRAN for Windows](https://cran.r-project.org/bin/windows/base/).
  * Install **Rtools** matching your R version (e.g. Rtools 4.6 for R 4.6) from [CRAN Rtools](https://cran.r-project.org/bin/windows/Rtools/). It provides the C++ compiler needed to install `imuAnalysis` (and any package that `renv::restore()` builds from source). Check it with `pkgbuild::has_build_tools(debug = TRUE)` once `renv::restore()` has run.
* **macOS**
  * Install **R** from [CRAN for macOS](https://cran.r-project.org/bin/macosx/) (choose the build matching your Mac: Apple Silicon `arm64` or Intel `x86_64`).
  * Install the Xcode Command Line Tools (C++ compiler, needed to install `imuAnalysis`) in Terminal:
    ```bash
    xcode-select --install
    ```
* **Linux (Ubuntu / Debian)**
  * Install **R** via `apt` (or follow the [CRAN Ubuntu instructions](https://cran.r-project.org/bin/linux/ubuntu/) for the latest R release):
    ```bash
    sudo apt-get update
    sudo apt-get install -y r-base r-base-dev
    ```
    (`r-base-dev` provides the C++ compiler needed to install `imuAnalysis`.)
  * Some R packages wrap C/C++ system libraries (such as `libcurl`, `libxml2`, or `libssl`). If `renv::restore()` reports a missing system header/library, install the corresponding `-dev` package via your distribution's package manager.

---

## 2. Get the repository and open the R project

1. On the [GitHub repository page](https://github.com/TheSpatialBrain/IMU-analysis/tree/main), click **<> Code** > **Download ZIP** and save the archive locally (or clone the repository with Git).
2. **Extract (unzip) the archive completely** before opening any files; do not run scripts from inside a compressed `.zip` preview window. *(On Windows, extracting to a short local path such as `C:\workshop\` rather than a deep `OneDrive` folder helps avoid path or sync issues.)*
3. Open the R project folder, `analysis/R`:
   * **RStudio:** **File > Open Project...**, then select `analysis/R/R.Rproj`.
   * **Positron:** **File > Open Folder...**, then select `analysis/R`.
4. The R console should start in `analysis/R`, and `.Rprofile` activates `renv` there automatically. On the very first start, `renv` may first download and install itself.

---

## 3. Restore the project's packages with `renv`

In the R console, run:

```r
renv::restore()
```

This installs the exact package versions recorded in `renv.lock` into a library private to this project, without touching your other R projects. Answer `y` when asked to proceed. It can take several minutes the first time.

---

## 4. Install the `imuAnalysis` package

Still in the R console, in `analysis/R`, run:

```r
install.packages(".", repos = NULL, type = "source")
```

This compiles the package's C++ code and installs `imuAnalysis` from the local source folder (`"."`) into the project library. In RStudio you can instead use **Build > Install** (or **Install** in the **Build** pane).

Then **restart R** (RStudio: **Session > Restart R**; Positron: **Restart R** in the console toolbar). On startup, `.Rprofile` loads `imuAnalysis` and prints a welcome banner. In any other session, load it with:

```r
library(imuAnalysis)
```

---

## 5. Check the installation

```r
library(imuAnalysis)

# Package help
help(package = "imuAnalysis")

# Calibration poses: 10 pitch-roll angle pairs
generate_pitch_roll_poses(10)

# Offsets from the example recording (draws the diagnostic figure)
offsets <- compute_offsets("../../data/calibration_data.txt", verbose = FALSE)
offsets
```

The offsets should be close to:

```console
      offset.x    offset.y    offset.z
acc 0.02585335  0.01875557 -0.02240823
gyr 2.67415578 -0.31763037  7.85534239
```

To run the package's tests (`tests/testthat/`):

```r
testthat::test_local()
```

All tests should pass (`[ FAIL 0 | WARN 0 | SKIP 0 | PASS 100 ]`).

---

## 6. After changing the package code

`library(imuAnalysis)` uses the **installed** copy of the package, so after editing files in `R/` or `src/`, reinstall it (step 4) and restart R.

**Maintainers:** `dev/sync_project.R` updates `DESCRIPTION`, regenerates the C++ interface (`Rcpp::compileAttributes()`) and the documentation (`man/`, `NAMESPACE`) from the roxygen comments, and reinstalls the package. It is not part of the package, so it also works before `imuAnalysis` is installed:

```r
source("dev/sync_project.R")
sync_project()                  # or sync_project(snapshot = TRUE) to also update renv.lock
```

It needs the packages `attachment`, `desc`, `devtools` and `renv`. `attachment` is not in `renv.lock`; install it once with `install.packages("attachment")`.

---

## 7. Troubleshooting

* **`there is no package called 'imuAnalysis'`:** The package is not installed in this project's library yet. Run step 4 from the `analysis/R` folder, then restart R.
* **Changes to `R/*.R` have no effect:** Reinstall the package (step 4) and restart R.
* **3D plots (`plot_fibonacci_sphere()`, `plot_pitch_roll_sequence()`) fail with "Package 'rgl' is required":** `rgl` is optional; install it with `renv::install("rgl")` (it is listed in `renv.lock`, so `renv::restore()` normally installs it).
* **Installing `imuAnalysis` fails with a compiler error (e.g. `make: not found`, `g++: command not found`, or a message about Rtools):** The C++ compiler is missing; install it as described in step 1 for your system, restart R, and run step 4 again.
* **`renv::restore()` fails to compile a package:** Install the compiler tools listed in step 1 for your system (Rtools on Windows, Xcode Command Line Tools on macOS, `-dev` system libraries on Linux), then run `renv::restore()` again.
