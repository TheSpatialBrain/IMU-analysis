# Installation instructions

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
│   ├── io.py                 # load_imu(), header parsing, plot_imu()
│   ├── calibration.py        # compute_offsets(), fit_acc_calibration()
│   ├── rotations.py          # pitch-roll poses on a Fibonacci sphere
│   ├── preprocessing.py      # subtract_offsets(), interpolate_saturated()
│   ├── blocks.py             # find_blocks() (contiguous-block detection)
│   ├── ahrs.py               # madgwick(), mahony(), ekf() attitude filters (Numba)
│   └── plotting.py           # plot_imu_ahrs(): IMU signals and AHRS outputs
├── notebooks/                # workshop notebooks (use `import imu_analysis`)
├── scripts/check_setup.py    # environment check (section 5)
└── tests/                    # run with `uv run pytest`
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

## 7. Fallback Option (Without `uv`)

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

## 8. Troubleshooting

* **`uv: command not found` (macOS/Linux) or `uv` is not recognized (Windows):** Open a brand-new terminal/PowerShell window after installing `uv`, or run `source ~/.bashrc` (or `source ~/.zshrc`) on Unix shells. Avoid running the installer with `sudo`.
* **`ModuleNotFoundError: No module named 'imu_analysis'` in a notebook:** The notebook is not using the project's `.venv/` interpreter. Run `uv sync` in the Python project folder, then select the `.venv/` interpreter as the notebook kernel (section 4).
* **Wrong working directory (`pyproject.toml` not found):** Run `pwd` (macOS/Linux) or `Get-Location` (Windows PowerShell) and `cd` into the folder containing `pyproject.toml` and `uv.lock` before running `uv sync`.
* **Python version mismatch error during `uv sync` or `uv python pin`:** Check `requires-python` in `pyproject.toml` and `.python-version`, or let `uv` install the required Python version automatically via `uv sync`.
* **Missing system development libraries on Linux:** If a package fails to build from source on Debian/Ubuntu, read the compiler/header error message, install the required `-dev` system package via `sudo apt-get install ...`, and re-run `uv sync`.
* **Editor imports wrong packages:** Confirm your editor is pointing to `.venv/bin/python` (macOS/Linux) or `.venv\Scripts\python.exe` (Windows) rather than a global or Conda Python installation.