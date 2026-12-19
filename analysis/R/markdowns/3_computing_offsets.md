# Computing offsets

## Contents
- [1. Glossary](#1-glossary)
- [2. Offset computation](#2-offset-computation)
  - [2.1 Data file](#21-data-file)
  - [2.2 Compute offsets](#22-compute-offsets)
  - [2.3 Graphical output](#23-graphical-output)

## 1. Glossary

- **ADC (Analog-to-Digital Converter):** Hardware circuitry that converts continuous analog signals (such as internal sensor voltages) into discrete digital counts.
- **IMU (Inertial Measurement Unit):** An electronic sensor package that measures motion—typically combining a 3-axis accelerometer (linear acceleration) and a 3-axis gyroscope (angular velocity), and often a 3-axis magnetometer (magnetic field).
- **Offset (Bias):** A systematic additive error present in a sensor channel under ideal reference conditions (zero rotation rate for a gyroscope; nominal gravity norm for an accelerometer).
- **PDF (Portable Document Format):** File format used here for the diagnostic plots generated during offset estimation.
- **RF (Reference Frame):** A coordinate system (origin and three orthogonal axes) used to express positions, orientations, accelerations, and rotations.
- **Scale factor (Stretch):** A multiplicative gain error that stretches or compresses a sensor axis relative to its nominal physical unit (for example, $g$ or $\text{deg/s}$).

## 2. Offset computation

### 2.1 Data file

- See [`1_math_framework.md`](../../docs/1_math_framework.md) for the gravity-norm calibration model and derivations.
- See [`2_acquiring_IMU_calibration_data.md`](../../docs/2_acquiring_IMU_calibration_data.md) for the warm-up and multi-orientation recording protocol.

### 2.2 Compute offsets

`compute_offsets()` calls `load_imu()` with `remap = FALSE`, so all estimates are computed in the native (unmapped) sensor RF before any coordinate remapping or axis inversion. It loads an unmapped IMU recording, detects stationary intervals from the gyroscope speed distribution, estimates gyroscope biases by averaging across those intervals, and fits accelerometer biases (and optionally axis stretch factors) by numerical optimization against the gravity norm while saving a diagnostic PDF and an optional offset table.

Step-by-step workflow of `compute_offsets()`:

1. **Load unmapped scaled data:** Calls `load_imu(fname, remap = FALSE, verbose = verbose, ...)` to scale channels to physical units ($g$ and $\text{deg/s}$) from header metadata or explicit overrides (`ra`, `rg`, `sf`), keeping raw axis orientations.
2. **Open the diagnostic PDF:** Opens a `.pdf` report in the same directory as `fname` with a 1-to-3 split layout (angular speed density on the left, acceleration time series on the right).
3. **Derive the immobility threshold:** Computes 3D angular speed $\sqrt{g_X^2 + g_Y^2 + g_Z^2}$, estimates kernel density below $20\,\text{deg/s}$, finds the mode `m` and half-maximum width `fw`, and sets `immth = m + zs * fw`.
4. **Detect stationary blocks:** Uses `findblocksCpp()` on frames below `immth`, keeping contiguous intervals lasting at least one full sampling period (`frequency(data)`).
5. **Trim transition margins:** Excludes `excl%` from the start and end of each detected block to remove turn-on/turn-off transients.
6. **Plot diagnostics:** Draws the angular speed density with the `immth` cutoff line, then overlays translucent shading for each trimmed hold on the `ax`, `ay`, and `az` traces using `xcol`, `ycol`, and `zcol`.
7. **Estimate gyroscope offsets:** Pools frames across all trimmed holds and takes the mean of `gx`, `gy`, and `gz` (padding with `NA` columns when `stretch = TRUE`).
8. **Estimate accelerometer offsets (and optional stretch):** Computes per-hold mean `(ax, ay, az)` values, then optimizes `acc_offset_optim()` (or `acc_offset_stretch_optim()` when `stretch = TRUE`) to minimize deviation from the $1\,g$ gravity norm.
9. **Format, optionally save, and return:** Assembles the 2-row matrix (`acc`, `gyr`), closes the PDF device, writes the table with `utils::write.table()` if `dest` is provided, and returns the matrix.

```R
fname <- "~/Git/IMU-calibration/data/calibration_data.txt"
offsets <- compute_offsets(fname)
offsets
```

The output is a $`2 \times 3`$ matrix containing estimated $`X`$, $`Y`$, and $`Z`$ offset values (columns) for accelerometers and gyroscopes (rows). Accelerometer offsets are in $`g`$, and gyroscope offsets are in $`\text{deg/s}`$ (when `stretch = TRUE`, additional stretch columns are appended).

``` console
      offset.x    offset.y   offset.z
acc 0.02584859  0.01880474 -0.0287729
gyr 2.67415578 -0.31763037  7.8553424
```

### 2.3 Graphical output

`compute_offsets()` saves a `.pdf` file containing a graphical report of the offset computation process:

<figure align="center">
  <img src="../../../pictures/compute_offsets_graphical_output.png" alt="Graphical output of `compute_offsets()`." height="300" />
  <figcaption><em>Figure 1: Graphical output of compute_offsets(). Shaded areas correspond to detected periods of immobility.</em></figcaption>
</figure>
