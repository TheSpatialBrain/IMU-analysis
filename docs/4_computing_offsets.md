# Computing offsets

## 1. Glossary and abbreviations

- **IMU (Inertial Measurement Unit):** An electronic sensor package that measures motion—typically combining a 3-axis accelerometer (linear acceleration) and a 3-axis gyroscope (angular velocity), and often a 3-axis magnetometer (magnetic field).
- **Offset (Bias):** A systematic additive error present in a sensor channel even under ideal reference conditions (zero rotation rate for a gyroscope; nominal gravity norm for an accelerometer).
- **RF (Reference Frame):** A coordinate system (origin and three orthogonal axes) used to express positions, orientations, accelerations, and rotations.
- **Scale factor (Stretch):** A multiplicative gain error that stretches or compresses a sensor axis relative to its nominal physical unit (for example, $g$ or $\text{deg/s}$).

---

## 2. Notes

Offsets are computed from an IMU recording in which the sensor is placed across a series of static orientations.

- For details on the two-motor calibration rig and pose sequence, see the [rig description](../rig/README.md) and [`1_generating_angle_pairs.md`](../analysis/R/markdowns/1_generating_angle_pairs.md).

> [!IMPORTANT]
> Offsets are estimated in the **native (unmapped) sensor reference frame (RF)**—that is, before coordinate remapping or axis inversion. Accordingly, the offset for $a_X$ (and likewise $a_Y$ and $a_Z$) applies to the original $a_X$ channel.

> [!NOTE]
> Magnetometer offsets are currently not computed because magnetometer channels are not used in this pipeline.

---

## 3. Origins of sensor offsets

In digital MEMS inertial sensors, **offsets** (or biases; the non-zero reading seen when a channel should ideally output zero) arise from a mix of manufacturing and operating effects. Tiny imperfections during wafer etching and packaging leave microscopic asymmetries in the proof masses and readout electronics, while analog-to-digital conversion and digital signal conditioning can add small fixed shifts. Offsets also drift over time and across conditions as temperature changes, mechanical stress builds up from soldering or PCB mounting/implant clamping, or the sensor ages, meaning a bias measured in one session or thermal state is not necessarily identical in another.

---

## 4. Gyroscope offsets

Gyroscope offset estimation is straightforward: each axis offset is the **mean channel value during periods of immobility**, when an ideal gyroscope would read zero angular velocity.

---

## 5. Accelerometer offsets

- For the full calibration principle and mathematical derivation, see [`1_math_framework.md`](./1_math_framework.md).

Accelerometer offset estimation is less direct because gravity is always present in static poses (a channel only reads zero when its axis is strictly perpendicular to the gravity vector). Offsets are therefore estimated by a **least-squares fit** that **minimizes** the sum of squared deviations of the calibrated acceleration norm from $1 g$:

$$\sum_{i=1}^{n}\Bigl( \sqrt { (\bar{a}_{x,i}-\alpha)^2 + (\bar{a}_{y,i}-\beta)^2 + (\bar{a}_{z,i}-\gamma)^2} - 1 \Bigr)^2$$

where $`n`$ is the number of immobility periods, $`\bar{a}_{x,i}`$, $`\bar{a}_{y,i}`$, and $`\bar{a}_{z,i}`$ are the mean acceleration components along each axis during the $`i\text{-th}`$ immobility period, and $`\alpha`$, $`\beta`$, and $`\gamma`$ are the bias offsets for $`a_x`$, $`a_y`$, and $`a_z`$, respectively.

When stretch factors are also estimated (`stretch = TRUE` in R, `stretch=True` in Python), each axis gets a scale factor $`s_x`$, $`s_y`$, $`s_z`$ and the minimized quantity becomes:

$$\sum_{i=1}^{n}\Bigl( \sqrt { s_x^2(\bar{a}_{x,i}-\alpha)^2 + s_y^2(\bar{a}_{y,i}-\beta)^2 + s_z^2(\bar{a}_{z,i}-\gamma)^2} - 1 \Bigr)^2$$

The fit (`fit_acc_calibration()`, in both R and Python) runs in two steps: offsets only, then offsets and stretch factors together, starting from those offsets. It requires at least 4 immobility periods for offsets only and 9 with stretch factors, reports approximate standard errors for each parameter, and warns when an axis never points close to straight up and straight down (never reaching $`\pm 0.8\,g`$), since that axis's offset and stretch factor are then poorly determined.

After subtracting these offsets, the Euclidean norm of the acceleration vector should remain close to $1\,g$ across static tilt orientations.

> [!NOTE]
> Residual norm fluctuations during static holds can reflect unmodeled **scale-factor (stretch)** errors or **axis non-orthogonality**. Normalizing calibrated IMU data by a running average of the acceleration norm is sometimes considered as a post-hoc fix, but it is somewhat artificial: the window must be long enough to avoid absorbing non-gravitational acceleration, and this heuristic can fail during slow or low-frequency passive motion.

---

## 6. Applying the offsets

`subtract_offsets()` (in both R and Python) corrects a recording with the table returned by `compute_offsets()`: it subtracts the gyroscope offsets, and applies $`s_x(a_x - \alpha)`$, $`s_y(a_y - \beta)`$, $`s_z(a_z - \gamma)`$ to the accelerometer (with $`s = 1`$ when no stretch factors were fitted).

The offsets are computed in the sensor's own axes (`compute_offsets()` loads the calibration recording with `remap = FALSE`), so they must be subtracted **before** the axes are rotated to the head reference frame. `load_imu()` does both in this order when given the offsets:

- R: `load_imu(fname, offsets = offsets)`
- Python: `load_imu(fname, offsets=offsets)`

With `apply_filter = TRUE` (R) or `apply_filter=True` (Python), `load_imu()` then also estimates the attitude with an AHRS filter (`filter_type`: `"ekf"`, the default, `"madgwick"` or `"mahony"`) and adds the quaternions (`qw, qx, qy, qz`), the gravitational acceleration (`ax_G, ay_G, az_G`) and the non-gravitational acceleration (`ax_R, ay_R, az_R`) as columns, ready for `plot_imu_dg()` / `plot_imu()` (see [the tilt estimation guide](5_tilt_estimation.md)).

The offsets must come from a calibration recording of the same IMU, ideally made close in time to the recording, since gyroscope offsets in particular change with temperature and over time. Walkthrough 4 (`4_running_ahrs_filters`) shows how to apply them and then run the AHRS filters.
