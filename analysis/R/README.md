# Installation instructions

## 1. Prerequisites

Install **R** and **RStudio**:

* **Windows**
  * Install **R** from [CRAN for Windows](https://cran.r-project.org/bin/windows/base/).
  * If `renv::restore()` needs to compile any package from source, install **Rtools** matching your R version from [CRAN Rtools](https://cran.r-project.org/bin/windows/Rtools/).
* **macOS**
  * Install **R** from [CRAN for macOS](https://cran.r-project.org/bin/macosx/) (choose the build matching your Mac: Apple Silicon `arm64` or Intel `x86_64`).
  * If a package requires building from source, install Xcode Command Line Tools in Terminal:
    ```bash
    xcode-select --install
    ```
  * Install **Git** via Homebrew (`brew install git`) or Xcode Command Line Tools.
* **Linux (Ubuntu / Debian)**
  * Install **R** via `apt` (or follow [CRAN Ubuntu instructions](https://cran.r-project.org/bin/linux/ubuntu/) for the latest R release):
    ```bash
    sudo apt-get update
    sudo apt-get install -y r-base
    ```
  * Some R packages wrap C/C++ system libraries (such as `libcurl`, `libxml2`, or `libssl`). If `renv::restore()` reports a missing system header/library, install the corresponding `-dev` package via your distribution's package manager.

---

## 2. Download the repository ZIP and open the project

1. On the [GitHub repository page](https://github.com/TheSpatialBrain/IMU-analysis/tree/main), click **<> Code** > **Download ZIP** and save the archive locally.
2. **Extract (unzip) the archive completely** before opening any files—do not run scripts from inside a compressed `.zip` preview window. *(On Windows, extracting to a short local path such as `C:\workshop\` rather than a deep `OneDrive` folder helps avoid path or sync issues.)*
3. Launch **RStudio**. In the top menu bar, click **File > Open Project...**, browse to the extracted R project folder (`analysis/R`), and select the `.Rproj` file.
Open the extracted folder and navigate to the R project directory (`analysis/R`).
4. Confirm `.Rprofile` runs on startup and activates `renv` in the R console.

---

## 3. Restore Project Packages with `renv`

In the R console, run:

```r
renv::restore()
```
