# imuAnalysis (R): installation instructions

`analysis/R` is an R package, **imuAnalysis**, with functions to load IMU recordings (`load_imu()`), compute calibration offsets (`compute_offsets()`), generate calibration poses (`generate_pitch_roll_poses()`) and estimate orientation (tilt) with the Madgwick, Mahony and EKF filters (`madgwick()`, `mahony()`, `ekf()`, written in C++). The walkthroughs in `markdowns/` use it.

There are two ways to use `imuAnalysis`:

* **To follow the workshop** (walkthroughs, tests, example data) or to change the package's code: work inside this repository, following sections 1 to 6. This takes four steps: install R, get the repository, restore the packages it depends on with `renv`, then install `imuAnalysis` itself.
* **To use `imuAnalysis` in a project of your own** (your own scripts or R Markdown/Quarto documents, in another folder): install R and a C++ compiler (section 1), then install the package from GitHub, as described in [section 7](#7-using-imuanalysis-in-your-own-r-project). You do not need to download this repository.

## 1. Prerequisites

Install **R** (4.6 or later recommended; the project was set up with R 4.6.2), an editor (**RStudio** or **Positron**), and a **C++ compiler**: `imuAnalysis` contains C++ code (the attitude filters) that is compiled when the package is installed.

* **Windows**
  * Install **R** from [CRAN for Windows](https://cran.r-project.org/bin/windows/base/).
  * Install **Rtools**, which provides the C++ compiler needed to install `imuAnalysis` (and any package that `renv::restore()` has to build from source). The Rtools version must match your R version: **R 4.5 and R 4.6 both use Rtools45** (there is no "Rtools46"). Download the installer from [CRAN Rtools](https://cran.r-project.org/bin/windows/Rtools/) and keep the default options (installation folder `C:\rtools45`): R finds it automatically, without changing `PATH`.
  * After installing Rtools, **restart RStudio or Positron** so that R sees it.
* **macOS**
  * Install **R** from [CRAN for macOS](https://cran.r-project.org/bin/macosx/) (choose the build matching your Mac: Apple Silicon `arm64` or Intel `x86_64`).
  * Install the Xcode Command Line Tools (C++ compiler, needed to install `imuAnalysis`) in Terminal, and click **Install** in the window that opens:
    ```bash
    xcode-select --install
    ```
    `xcode-select -p` then prints the tools' folder (e.g. `/Library/Developer/CommandLineTools`). Re-run `xcode-select --install` after a major macOS update if compiling stops working (see Troubleshooting).
  * A Fortran compiler is **not** needed for `imuAnalysis` (its compiled code is C++ only). It is only needed if `renv::restore()` has to build a package with Fortran code from source; see [R for macOS tools](https://mac.r-project.org/tools/) in that case.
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

First check that R can find the C++ compiler installed in step 1 (any system):

```r
pkgbuild::has_build_tools(debug = TRUE)
```

It should print `TRUE`. If it prints `FALSE` (or, on Windows, a message that Rtools is required), the compiler is missing or R does not see it yet: install it as in step 1 and restart RStudio or Positron.

Then, still in the R console, in `analysis/R`, run:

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

## 7. Using `imuAnalysis` in your own R project

`imuAnalysis` is not on CRAN: `install.packages("imuAnalysis")` will fail (*package 'imuAnalysis' is not available*). Install it directly from this GitHub repository instead. The package lives in the `analysis/R` subfolder of the repository, which the installation command must name. Installing it also installs, from CRAN, the packages it depends on (`dygraphs`, `htmltools`, `Rcpp`, `stringr`).

You need R and a **C++ compiler** (Rtools on Windows, the Xcode Command Line Tools on macOS, `r-base-dev` on Linux: see section 1), since the attitude filters are compiled during installation. Check the compiler with `pkgbuild::has_build_tools(debug = TRUE)` (after `install.packages("pkgbuild")` if needed): it should print `TRUE`.

### 7.1 Installing from GitHub

Run **one** of the following in the R console of your project. With [`pak`](https://pak.r-lib.org/) (recommended; install it once with `install.packages("pak")`):

```r
pak::pak("TheSpatialBrain/IMU-analysis/analysis/R")
```

or with `remotes` (install it once with `install.packages("remotes")`):

```r
remotes::install_github("TheSpatialBrain/IMU-analysis", subdir = "analysis/R")
```

**If your project uses `renv`**, install with `renv` instead (note the `:` before the subfolder), then record it in your project's `renv.lock`:

```r
renv::install("TheSpatialBrain/IMU-analysis:analysis/R")
renv::snapshot()
```

`renv.lock` then records the exact commit of `imuAnalysis` that was installed, and `renv::restore()` reinstalls that same version on another computer (it needs a C++ compiler too).

Then, in your scripts:

```r
library(imuAnalysis)

offsets <- compute_offsets("path/to/calibration_recording.txt")  # same IMU
imu <- load_imu("path/to/recording.txt", offsets = offsets, apply_filter = TRUE)
plot_imu_dg(imu, tlim = c(0, 60))  # first minute
```

`load_imu()` subtracts the offsets, expresses the signals in the head reference frame and, with `apply_filter = TRUE`, estimates the attitude with the EKF (`filter_type = "madgwick"` or `"mahony"` for the other filters): `imu` is a time series (`ts`) with the columns `ax, ay, az` (g), `gx, gy, gz` (deg/s), `temp`, the quaternions `qw, qx, qy, qz`, the gravitational acceleration `ax_G, ay_G, az_G` (g; it gives the tilt of the head) and the non-gravitational (residual) acceleration `ax_R, ay_R, az_R` (g; measured minus gravitational). `plot_imu_dg()` then shows the gravitational acceleration (over the raw acceleration), the non-gravitational acceleration and the angular velocity. The walkthroughs (`markdowns/`) show each step in detail, including how to run the filters with other settings. Help pages: `help(package = "imuAnalysis")`.

### 7.2 Updating, or choosing a version

To **update** to the latest version on GitHub, run the installation command again, then restart R (with `renv`, also run `renv::snapshot()`).

For reproducible analyses (e.g. for a publication), you can install a given version: add `@` and a commit, branch or tag name. For example, for commit `d53da36` (copy commit identifiers from the repository's [commit history](https://github.com/TheSpatialBrain/IMU-analysis/commits/main)):

```r
pak::pak("TheSpatialBrain/IMU-analysis/analysis/R@d53da36")
remotes::install_github("TheSpatialBrain/IMU-analysis", subdir = "analysis/R", ref = "d53da36")
renv::install("TheSpatialBrain/IMU-analysis:analysis/R@d53da36")
```

`packageDescription("imuAnalysis")$RemoteSha` shows the commit that is installed.

### 7.3 From a local copy, to change `imuAnalysis` while using it

If you want to modify `imuAnalysis`, download this repository (section 2), then install your local copy from your project (adapt the path to where you put the repository):

```r
install.packages("path/to/IMU-analysis/analysis/R", repos = NULL, type = "source")
```

Run it again, and restart R, after each change. While developing, `devtools::load_all("path/to/IMU-analysis/analysis/R")` loads the current code without installing it.

### 7.4 What is not included

The package contains the functions and their help pages only. The example recordings (`data/`), the walkthroughs and the documentation (`docs/`) stay in this repository: download it (section 2) to use them. The welcome banner printed in section 4 comes from this repository's `.Rprofile`, so it does not appear in your own projects.

---

## 8. Troubleshooting

* **`there is no package called 'imuAnalysis'`:** The package is not installed in this project's library yet. In this repository, run step 4 from the `analysis/R` folder; in your own project, install it as in section 7. Then restart R. (Each `renv` project has its own library: a package installed in one is not seen by the others.)
* **`package 'imuAnalysis' is not available` with `install.packages("imuAnalysis")`:** The package is not on CRAN; install it from GitHub as in section 7.
* **Installing from GitHub fails with `HTTP error 403` or a message about the GitHub API rate limit:** GitHub limits anonymous downloads. Wait an hour, or create a free GitHub personal access token and give it to R, as explained in the [`usethis` guide](https://usethis.r-lib.org/articles/git-credentials.html), then try again.
* **Changes to `R/*.R` have no effect:** Reinstall the package (step 4) and restart R.
* **3D plots (`plot_fibonacci_sphere()`, `plot_pitch_roll_sequence()`, or `engine = "rgl"` in `new_plot_3d()`) fail with "Package 'rgl' is required" or "needs the rgl package":** `rgl` is optional; install it with `renv::install("rgl")` (it is listed in `renv.lock`, so `renv::restore()` normally installs it). The other 3D plots of the sphere functions use base graphics by default and do not need it.
* **Installing `imuAnalysis` fails with a compiler error (e.g. `make: not found`, `g++: command not found`, or a message about Rtools):** The C++ compiler is missing or not found; install it as described in step 1 for your system, restart RStudio or Positron, check it with `pkgbuild::has_build_tools(debug = TRUE)`, and run step 4 again.
* **Windows: "Rtools is required to build R packages, but is not currently installed" although Rtools is installed:** The Rtools version does not match your R version (R 4.5 and 4.6 need Rtools45), or R was not restarted after installing it. In R, `Sys.which("make")` should show a path in the Rtools folder (e.g. `C:\rtools45\usr\bin\make.exe`).
* **macOS: `xcrun: error: invalid active developer path`, or `'cmath' file not found` / missing C++ headers, typically after a macOS or Xcode update:** The Command Line Tools need reinstalling. Run `xcode-select --install` in Terminal; if the error persists, follow the reinstallation steps in [this guide](https://blog.thecoatlessprofessor.com/programming/cpp/r-compiler-tools-for-rcpp-on-macos/), then restart RStudio or Positron.
* **`renv::restore()` fails to compile a package:** Install the compiler tools listed in step 1 for your system (Rtools on Windows, Xcode Command Line Tools on macOS, `-dev` system libraries on Linux), then run `renv::restore()` again.
