# Installation instructions

There are two ways to use the Python package `imu_analysis`:

* **To follow the workshop** (notebooks, tests, example data) or to change the package's code: work inside this repository, following sections 1 to 6.
* **To use `imu_analysis` in a project of your own** (your own scripts, notebooks or analysis pipeline, in another folder): install it in that project from GitHub, as described in [section 7](#7-using-imu_analysis-in-your-own-python-project). You still need `uv` (section 1), or `pip`; you do not need to download this repository.

---

## 1. Install `uv` (Before the Session)

Install `uv` once before the workshop. `uv` manages the local virtual environment (`.venv`), resolves exact locked versions from `uv.lock`, and can download a compatible Python interpreter if needed.

### macOS and Linux (Terminal)

Run the standalone installer:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

*(If `curl` is unavailable on Ubuntu/Linux, use `wget -qO- https://astral.sh/uv/install.sh | sh`.)*

Reload your shell configuration or open a **new** terminal window so `~/.local/bin` is on your `PATH`:

```bash
source ~/.bashrc
```

*(On Zsh, run `source ~/.zshrc` instead.)*

### Windows (PowerShell)

Open **PowerShell** and run:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Close and reopen PowerShell after installation so `uv` is available on your `PATH`.

### Verify `uv` Is Installed

In a new terminal or PowerShell window, run:

```bash
uv --version
```

If you see a version number (for example, `uv 0.x.x`), `uv` is ready.

---

## 2. Download and Extract the Repository ZIP

1. On the [GitHub repository page](https://github.com/TheSpatialBrain/IMU-analysis/tree/main), click **<> Code** > **Download ZIP** and save the archive to your computer.
2. **Extract (unzip) the archive completely** before opening files or running commands. Do **not** run scripts from inside a compressed `.zip` preview window.
   * **Windows tip:** Extract to a short local folder path such as `C:\workshop\` rather than a deep `OneDrive` folder to avoid path-length or cloud-sync lock issues.
3. Open a terminal (or PowerShell on Windows) and change directory (`cd`) into the **Python project folder** (`analysis/python/`, the directory containing `pyproject.toml` and `uv.lock`). The extracted folder is usually named `IMU-analysis-main`:

```bash
cd path/to/IMU-analysis-main/analysis/python
```

---

## 3. Create the Isolated Environment (`uv sync`)

From inside the Python project folder containing `pyproject.toml` and `uv.lock`, run:

```bash
uv sync
```

What `uv sync` does:
* Creates a project-isolated `.venv/` folder inside the Python project directory.
* Uses a compatible Python version matching `requires-python` in `pyproject.toml` (and `.python-version` if present), downloading one via `uv` if needed without touching system Python.
* Installs the exact package versions recorded in `uv.lock` into `.venv/`.
* Installs this project's own package, `imu_analysis` (from `src/imu_analysis/`), in editable mode: notebooks and scripts can `import imu_analysis`, and edits to its source files take effect without reinstalling.

### Project layout

```
analysis/python/
├── pyproject.toml, uv.lock   # project definition and pinned versions
├── src/imu_analysis/         # the package
│   ├── io.py                 # load_imu(), header parsing
│   ├── calibration.py        # compute_offsets(), fit_acc_calibration()
│   ├── rotations.py          # pitch-roll poses on a Fibonacci sphere
│   ├── preprocessing.py      # subtract_offsets(), interpolate_saturated()
│   ├── blocks.py             # find_blocks() (contiguous-block detection)
│   ├── ahrs.py               # madgwick(), mahony(), ekf() attitude filters (Numba)
│   ├── plotting.py           # plot_imu(): IMU signals and AHRS outputs
│   ├── sphere.py             # directions on the sphere: map projection, angles, histograms
│   └── sphere_plotting.py    # sphere maps, spherical histograms, 3D plots
├── notebooks/                # workshop notebooks (use `import imu_analysis`)
├── scripts/check_setup.py    # environment check (section 5)
├── tests/                    # run with `uv run pytest`
└── THIRD_PARTY_LICENSES.md   # licenses of adapted code (angle_visualization, DISSeCT)
```

---

## 4. Select the Virtual Environment Interpreter in Your IDE

Open the **Python project folder** (the directory containing `.venv/`, `pyproject.toml`, and `uv.lock`) in your editor so project environments are discovered properly.

### Positron

1. Open the project folder via **File > Open Folder...**.
2. Click the **Interpreter / Session selector** in the top-right corner of the Positron window (or open the Command Palette with `Ctrl+Shift+P` / `Cmd+Shift+P` and choose **Interpreter: Select Session**).
3. Select the Python interpreter inside `.venv/` (`.venv/bin/python` on macOS/Linux or `.venv\Scripts\python.exe` on Windows).
4. If `.venv/` does not appear immediately after running `uv sync`, open the Command Palette and run **Interpreter: Discover All Interpreters**, then select the `.venv` interpreter.

### VS Code or Cursor

1. Open the project folder via **File > Open Folder...**.
2. Open the Command Palette (`Ctrl+Shift+P` / `Cmd+Shift+P`), run **Python: Select Interpreter**, and choose the interpreter inside `.venv/` (`.venv/bin/python` on macOS/Linux or `.venv\Scripts\python.exe` on Windows).

---

## 5. Verify Your Setup (`check_setup.py`)

Run the environment check script inside the `uv` environment:

```bash
uv run python scripts/check_setup.py
```

Confirm that:
* The reported Python version matches the expected workshop version.
* The working directory points to your Python project folder.
* All required packages import cleanly with no `[MISSING]` entries and `Setup check passed.` prints at the end.

---

## 6. Running Workshop Scripts and Using an Editor

### From the Terminal

Run scripts or notebooks inside the project environment using `uv run` (no manual environment activation required):

```bash
uv run python script_name.py
```

### In VS Code, Cursor, or Positron

1. Open the Python project folder (or workspace) in your editor.
2. Open the Python interpreter selector / command palette (**Python: Select Interpreter**) and choose the interpreter inside `.venv/`:
   * **macOS / Linux:** `.venv/bin/python`
   * **Windows:** `.venv\Scripts\python.exe`

---

## 7. Using `imu_analysis` in Your Own Python Project

`imu_analysis` is not published on PyPI: `pip install imu-analysis` or `pip install imu-analysis-python` will fail with *No matching distribution found*. Install it directly from this GitHub repository instead. Two names are involved:

* **`imu-analysis-python`** is the name you **install** (the *distribution* name, in `pyproject.toml`);
* **`imu_analysis`** is the name you **import** in your code.

The package lives in the `analysis/python` subfolder of the repository, which the installation command must point to with `#subdirectory=analysis/python`. Installing it also installs its dependencies (NumPy, pandas, SciPy, Matplotlib, Numba). It needs Python 3.11 or later.

### 7.1 With `uv` (recommended)

If your project does not have a `pyproject.toml` yet, create one first: open a terminal in your project folder and run `uv init` (once). Then add `imu_analysis`:

```bash
uv add "imu-analysis-python @ git+https://github.com/TheSpatialBrain/IMU-analysis#subdirectory=analysis/python"
```

This needs **Git** to be installed (check with `git --version`; on Windows, install [Git for Windows](https://git-scm.com/download/win), then open a new terminal). `uv add`:

* adds `imu-analysis-python` to the `dependencies` of your `pyproject.toml`, and records where it comes from in a `[tool.uv.sources]` table:
  ```toml
  [tool.uv.sources]
  imu-analysis-python = { git = "https://github.com/TheSpatialBrain/IMU-analysis", subdirectory = "analysis/python" }
  ```
* records the exact commit it installed in your `uv.lock`, so that your project keeps the same version of `imu_analysis` (on another computer too, after `uv sync`) until you decide to update it;
* installs it into your project's `.venv/`.

Then use it in your scripts or notebooks (run them with `uv run`, or select the project's `.venv/` interpreter in your editor as in section 4):

```python
import imu_analysis as ia

offsets = ia.compute_offsets("path/to/calibration_recording.txt")  # same IMU
imu = ia.load_imu("path/to/recording.txt", offsets=offsets, apply_filter=True)
ia.plot_imu(imu, tlim=(0, 60))  # first minute
```

`load_imu()` subtracts the offsets, expresses the signals in the head reference frame and, with `apply_filter=True`, estimates the attitude with the EKF (`filter_type="madgwick"` or `"mahony"` for the other filters): `imu` has the columns `time`, `ax, ay, az` (g), `gx, gy, gz` (deg/s), `temp`, the quaternions `qw, qx, qy, qz`, the gravitational acceleration `ax_G, ay_G, az_G` (g; it gives the tilt of the head) and the non-gravitational (residual) acceleration `ax_R, ay_R, az_R` (g; measured minus gravitational). `plot_imu()` then shows the gravitational acceleration (over the raw acceleration), the non-gravitational acceleration and the angular velocity. The notebooks (`notebooks/`) show each step in detail, including how to run the filters with other settings.

**Updating** to the latest version of `imu_analysis` on GitHub:

```bash
uv lock --upgrade-package imu-analysis-python
uv sync
```

**Choosing a version.** For reproducible analyses (e.g. for a publication), you can pin a given version: add `@` and a commit, branch or tag name after the repository address. For example, for commit `d53da36` (copy commit identifiers from the repository's [commit history](https://github.com/TheSpatialBrain/IMU-analysis/commits/main)):

```bash
uv add "imu-analysis-python @ git+https://github.com/TheSpatialBrain/IMU-analysis@d53da36#subdirectory=analysis/python"
```

`uv` writes it as `rev = "d53da36"` in `[tool.uv.sources]`; run the same command with another commit to change version.

### 7.2 With `pip`

In the virtual environment (or Conda environment) of your project, activated:

```bash
python -m pip install "imu-analysis-python @ git+https://github.com/TheSpatialBrain/IMU-analysis#subdirectory=analysis/python"
```

To pin a version, add `@<commit>` after the repository address, as above. To record it in a `requirements.txt` file, put that same line (without `python -m pip install` and the quotes) in the file.

### 7.3 Without Git

If Git is not installed (and cannot be), install from the ZIP archive that GitHub generates for the `main` branch; this works with `pip` and `uv add` alike:

```bash
python -m pip install "imu-analysis-python @ https://github.com/TheSpatialBrain/IMU-analysis/archive/refs/heads/main.zip#subdirectory=analysis/python"
```

For a given commit, replace `refs/heads/main` by the commit identifier (e.g. `archive/d53da36.zip`).

### 7.4 From a local copy, to change `imu_analysis` while using it

If you want to modify `imu_analysis` and see the changes in your own project at once, download this repository (section 2), then, from your project folder, install the local copy in *editable* mode (adapt the path to where you put the repository):

```bash
uv add --editable ../IMU-analysis/analysis/python
```

(With `pip`: `python -m pip install -e ../IMU-analysis/analysis/python`.) Edits to the files in `analysis/python/src/imu_analysis/` then take effect without reinstalling (restart the Python kernel of a running notebook). Note that `uv` records this local path in your `pyproject.toml`: the project then only works on computers where the repository sits at the same place relative to it.

### 7.5 What is not included

The package contains the functions only. The example recordings (`data/`), the notebooks and the documentation (`docs/`) stay in this repository: download it (section 2) to use them.

---

## 8. Fallback Option (Without `uv`)

If `uv` cannot be installed on a restricted workstation and Python 3.11 or later is already installed, use standard `venv` and `pip`. From inside the Python project folder, `pip install -e .` installs the dependencies listed in `pyproject.toml` (without the exact versions pinned in `uv.lock`):

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
python scripts/check_setup.py
```

### Windows (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
python scripts/check_setup.py
```

---

## 9. Troubleshooting

* **`uv: command not found` (macOS/Linux) or `uv` is not recognized (Windows):** Open a brand-new terminal/PowerShell window after installing `uv`, or run `source ~/.bashrc` (or `source ~/.zshrc`) on Unix shells. Avoid running the installer with `sudo`.
* **`ModuleNotFoundError: No module named 'imu_analysis'` in a notebook:** The notebook is not using the project's `.venv/` interpreter. Run `uv sync` in the Python project folder, then select the `.venv/` interpreter as the notebook kernel (section 4).
* **Wrong working directory (`pyproject.toml` not found):** Run `pwd` (macOS/Linux) or `Get-Location` (Windows PowerShell) and `cd` into the folder containing `pyproject.toml` and `uv.lock` before running `uv sync`.
* **Python version mismatch error during `uv sync` or `uv python pin`:** Check `requires-python` in `pyproject.toml` and `.python-version`, or let `uv` install the required Python version automatically via `uv sync`.
* **Missing system development libraries on Linux:** If a package fails to build from source on Debian/Ubuntu, read the compiler/header error message, install the required `-dev` system package via `sudo apt-get install ...`, and re-run `uv sync`.
* **`pip install imu-analysis` (or `imu-analysis-python`): `No matching distribution found`:** The package is not on PyPI; install it from GitHub as in section 7.
* **`git` not found, or `Git operation failed`, when installing from GitHub (section 7):** Install Git (on Windows, [Git for Windows](https://git-scm.com/download/win)) and open a new terminal, or install from the ZIP archive (section 7.3).
* **`ModuleNotFoundError: No module named 'imu_analysis'` in your own project:** `imu_analysis` was installed in another environment than the one running your code. With `uv`, run your code with `uv run` from your project folder, or select your project's `.venv/` interpreter in your editor; with `pip`, activate your project's environment before installing.
* **Editor imports wrong packages:** Confirm your editor is pointing to `.venv/bin/python` (macOS/Linux) or `.venv\Scripts\python.exe` (Windows) rather than a global or Conda Python installation.