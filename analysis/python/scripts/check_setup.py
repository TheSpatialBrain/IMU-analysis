import importlib
import sys
from pathlib import Path

REQUIRED_PACKAGES = ["numpy", "scipy", "pandas", "matplotlib", "numba", "imu_analysis"]

print(f"Python: {sys.version.split()[0]} ({sys.platform})")
print(f"Working directory: {Path.cwd()}")

missing = []
for pkg in REQUIRED_PACKAGES:
    try:
        mod = importlib.import_module(pkg)
        version = getattr(mod, "__version__", "installed")
        print(f"[OK] {pkg}: {version}")
    except ImportError:
        missing.append(pkg)
        print(f"[MISSING] {pkg}")

if missing:
    raise SystemExit(f"Missing packages: {', '.join(missing)}. Run `uv sync` first.")

print("Setup check passed.") 