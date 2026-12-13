# Two-motor IMU calibration: generating pitch-roll angle pairs

## 1. Setup overview

The goal is to drives a **two-motor rig** to orient an **inertial measurement unit (IMU)** across a sequence of static tilt poses so accelerometer offsets (and optionally axis stretch factors) can be estimated from stationary holds. Each motor steps through a series of pitch and roll angles while the IMU pauses between moves, letting `compute_offsets()`, `acc_offset_optim()`, and `acc_offset_stretch_optim()` fit the sensor biases from static accelerometer readings.

For the full mathematical framework, see [`math_framework.md`](../../docs/math_framework.md), including:

---

## 2. Generate a series of pitch-roll angle pairs

Start by sourcing the functions in [`compute_rotation_sequence.R`](./R/compute_rotation_sequence.R):

```
source("path_to/IMU-calibration/analysis/r/R/compute_rotation_sequence.R")
```