# Computing offsets

## 1. Glossary

- **IMU (Inertial Measurement Unit):** An electronic sensor package that measures motion—typically combining a 3-axis accelerometer (linear acceleration) and a 3-axis gyroscope (angular velocity), and often a 3-axis magnetometer (magnetic field).
- **Offset (Bias):** A systematic additive error present in a sensor channel under ideal reference conditions (zero rotation rate for a gyroscope; nominal gravity norm for an accelerometer).
- **RF (Reference Frame):** A coordinate system (origin and three orthogonal axes) used to express positions, orientations, accelerations, and rotations.
- **Scale factor (Stretch):** A multiplicative gain error that stretches or compresses a sensor axis relative to its nominal physical unit (for example, $g$ or $\text{deg/s}$).

---

## 2. Offset computation

### 2.1 Data file

- See [`1_math_framework.md`](../../../docs/1_math_framework.md) for the gravity-norm calibration model and derivations.
- See [`2_acquiring_IMU_calibration_data.md`](../../../docs/2_acquiring_IMU_calibration_data.md) for the warm-up and multi-orientation recording protocol.

### 2.2 Compute offsets

`compute_offsets()` calls `load_imu()` with `remap = FALSE`, so all estimates are computed in the native (unmapped) sensor RF before any coordinate remapping or axis inversion. It loads an unmapped IMU recording, detects stationary intervals from the gyroscope speed distribution, estimates gyroscope biases by averaging across those intervals, and fits accelerometer biases (and optionally axis stretch factors) by least squares against the gravity norm. It draws a diagnostic figure (unless `plot = FALSE`) and can save the offset table to a file (`dest`).

Step-by-step workflow of `compute_offsets()`:

1. **Load unmapped scaled data:** Calls `load_imu(fname, remap = FALSE)` to scale channels to physical units ($g$ and $\text{deg/s}$) from header metadata.
2. **Derive the immobility threshold:** Computes 3D angular speed $\sqrt{g_X^2 + g_Y^2 + g_Z^2}$, estimates kernel density below $20\,\text{deg/s}$, finds the mode `m` and half-maximum width `fw`, and sets `immth = m + zs * fw`.
3. **Detect stationary blocks:** Uses `findblocksCpp()` on frames below `immth`, keeping contiguous intervals lasting at least one full sampling period (`frequency(data)`).
4. **Trim transition margins:** Excludes `excl%` from the start and end of each detected block to remove turn-on/turn-off transients.
5. **Estimate gyroscope offsets:** Pools frames across all trimmed holds and takes the mean of `gx`, `gy`, and `gz` (padding with `NA` columns when `stretch = TRUE`).
6. **Estimate accelerometer offsets (and optional stretch):** Computes per-hold mean `(ax, ay, az)` values, then fits the offsets (and, when `stretch = TRUE`, one stretch factor per axis) by least squares with `fit_acc_calibration()`, so that the calibrated acceleration norm is as close as possible to $1 g$ in every hold. See [`4_computing_offsets.md`](../../../docs/4_computing_offsets.md) for the formulas.

```R
fname <- "~/Git/IMU-analysis/data/calibration_data.txt"
offsets <- compute_offsets(fname)
offsets
```

The output is a $`2 \times 3`$ matrix containing estimated $`X`$, $`Y`$, and $`Z`$ offset values (columns) for accelerometers and gyroscopes (rows). Accelerometer offsets are in $`g`$, and gyroscope offsets are in $`\text{deg/s}`$ (when `stretch = TRUE`, additional stretch columns are appended).

``` console
      offset.x    offset.y   offset.z
acc 0.02585335  0.01875557 -0.02240823
gyr 2.67415578 -0.31763037  7.85534239
```

### 2.3 Graphical output

`compute_offsets()` draws a graphical report of the offset computation process on the current graphics device (set `plot = FALSE` to skip it):

<figure align="center">
  <img src="../../../pictures/compute_offsets_graphical_output.png" alt="Graphical output of `compute_offsets()`." height="300" />
  <figcaption><em>Figure 1: Graphical output of compute_offsets(). Shaded areas correspond to detected periods of immobility.</em></figcaption>
</figure>
