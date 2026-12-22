# Running the AHRS filters

An **AHRS filter** (Attitude and Heading Reference System) estimates the orientation of the IMU at each sample by combining the gyroscope, which measures how the orientation changes, with the accelerometer, which gives the direction of gravity when the IMU is not accelerating. The package provides C++ versions of three filters of the Python package [ahrs](https://github.com/Mayitzin/ahrs) (version 0.4.0): `madgwick()`, `mahony()` and `ekf()` (Extended Kalman Filter). See [`5_tilt_estimation.md`](../../../docs/5_tilt_estimation.md) for the principles of these filters and of quaternions.

This walkthrough shows how to:

1. load an IMU recording into a data frame;
2. subtract the offsets of the accelerometer and gyroscope (see walkthrough 3);
3. express the signals in the reference frame of the head;
4. run the Madgwick and EKF filters;
5. get the gravitational and non-gravitational components of the acceleration;
6. compare the two filters.

The example recording comes from DISSeCT (Fayat et al., PLoS Biology, 2025; [R](https://github.com/TheSpatialBrain/DISSeCT-imu-R) and [Python](https://github.com/TheSpatialBrain/DISSeCT-imu-python) implementations): the first 10 minutes of a recording of an IMU on the head of a rat, at 300 Hz. It is the same file, and the same steps, as in the Python notebook `analysis/python/notebooks/4_running_ahrs_filters.ipynb`; both give the same results.

---

## 1. Loading the recording

`data/example_imu.csv` has one row per sample: the sample counter of the IMU (`counter`), the accelerometer (`ax`, `ay`, `az`, in $`g`$) and the gyroscope (`gx`, `gy`, `gz`, in $`\text{deg/s}`$).

> **N.B.** In this file, the offsets were already subtracted, and the axes were rotated to the reference frame of the head: $`x`$ towards the snout, $`y`$ to the left, $`z`$ to the top of the head.

```R
library(imuAnalysis)

fname <- "~/Git/IMU-analysis/data/example_imu.csv"  # adapt to the folder of your clone
sr <- 300  # sampling rate, Hz
col_acc <- c("ax", "ay", "az")  # accelerometer, in g
col_gyr <- c("gx", "gy", "gz")  # gyroscope, in deg/s

df <- read.csv(fname)
df$time <- (seq_len(nrow(df)) - 1) / sr  # in s
cat(nrow(df), "samples,", nrow(df) / sr / 60, "min\n")
head(df, 3)
```

``` console
180000 samples, 10 min
  counter         ax          ay        az        gx       gy       gz
1  703455 -0.4372012  0.12442773 0.5291875 -51.78833 74.55444 15.10620
2  703456 -0.4872500  0.11441797 0.4691289 -61.30981 59.32617 13.82446
3  703457 -0.5939395 -0.02913672 0.4063848 -63.07983 46.93604 13.21411
         time
1 0.000000000
2 0.003333333
3 0.006666667
```

---

## 2. Subtracting the offsets

Walkthrough 3 computes the offsets with `compute_offsets()`, which returns a table with one row per sensor (`acc`, `gyr`) and the columns `offset.x`, `offset.y`, `offset.z`, plus `stretch.x`, `stretch.y`, `stretch.z` for the accelerometer when `stretch = TRUE`. The corrected measurements are:

- gyroscope: $`\boldsymbol{\omega} - \mathbf{o}_\text{gyr}`$;
- accelerometer: $`\mathbf{s} \circ (\mathbf{a} - \mathbf{o}_\text{acc})`$, with $`\circ`$ the element-wise product (and $`\mathbf{s} = 1`$ without stretch factors).

`subtract_offsets()` applies these corrections to a data frame, matrix or time series, and leaves its other columns unchanged.

The offsets must come from a calibration recording of **the same IMU**, and be applied in the same axes: `compute_offsets()` works in the sensor's own axes (`load_imu(..., remap = FALSE)`), so subtract the offsets before any change of axes. When reading a raw recording, `load_imu(fname, offsets = offsets)` does both in the right order: it subtracts the offsets, then aligns the axes to the head reference frame (section 3).

The example recording is already corrected, so we use neutral offsets (0) and stretch factors (1) here, which leave the data unchanged. With your own data, replace them with the output of `compute_offsets()`, as shown in the comment.

```R
# With your own data, compute the offsets from a calibration recording of the same IMU:
# offsets <- compute_offsets("path/to/calibration_data.txt", stretch = TRUE)
offsets <- rbind(
  acc = c(offset.x = 0, offset.y = 0, offset.z = 0, stretch.x = 1, stretch.y = 1, stretch.z = 1),
  gyr = c(offset.x = 0, offset.y = 0, offset.z = 0, stretch.x = NA, stretch.y = NA, stretch.z = NA)
)

df <- subtract_offsets(df, offsets)
offsets
```

``` console
    offset.x offset.y offset.z stretch.x stretch.y stretch.z
acc        0        0        0         1         1         1
gyr        0        0        0        NA        NA        NA
```

---

## 3. Aligning the reference frame

The accelerometer and gyroscope measure along the axes of the sensor chip, which are generally not those of the head. `load_imu()` expresses them in the reference frame of the head (step 8 of the function, when `remap = TRUE`): $`+x`$ towards the nose, $`+y`$ towards the left ear, $`+z`$ towards the top of the head. For MPTek's wireless IMU, it does so in two steps:

1. `rotate_V_CCW_about_z()` rotates the vectors by $`45^\circ`$ counter-clockwise about the $`z`$ axis of the sensor, which expresses them in an intermediate frame aligned with the PCB;
2. `apply_invmatrix()` applies the axis-remapping and sign-inversion matrix $`\mathrm{diag}(1, -1, -1)`$, a $`180^\circ`$ rotation about $`x`$, since the sensor is soldered on the bottom face of the PCB.

The offsets are computed in the sensor's own axes, so this alignment comes after subtracting them (section 2).

> **Warning:** the rotation angle and the remapping matrix depend on the orientation of the sensor: on how the chip is placed in the IMU and how the IMU is mounted on the head. The values below are those of MPTek's wireless IMU on the head implant described in the documentation. Check them for your own hardware, for example with known static orientations (gravity along $`\pm x`$, $`\pm y`$, $`\pm z`$), as explained in [Coordinate frame transformations](../../../docs/3_reading_IMU_data.md#3-coordinate-frame-transformations).

The example recording is already in the reference frame of the head, so the code below is an example only: the lines that would change the data are commented out.

```R
angle <- pi / 4  # step 1: 45 deg counter-clockwise about z (sensor frame -> intermediate frame)
invmat <- matrix(  # step 2: axis remapping and sign inversion (intermediate frame -> head frame)
  c(1,  0,  0,
    0, -1,  0,
    0,  0, -1),
  nrow = 3, byrow = TRUE
)

# Example only: the example recording is already in the head reference frame.
# With data in the sensor's axes (offsets already subtracted), uncomment:
# df[col_acc] <- apply_invmatrix(rotate_V_CCW_about_z(as.matrix(df[col_acc]), angle), invmat)
# df[col_gyr] <- apply_invmatrix(rotate_V_CCW_about_z(as.matrix(df[col_gyr]), angle), invmat)
```

---

## 4. Running the filters

All filters take the gyroscope in **rad/s**, the accelerometer in any unit (only its direction is used) and the sampling rate, and return one unit quaternion per sample: a matrix with columns `w`, `x`, `y`, `z`. The first quaternion is the orientation given by the first accelerometer sample.

```R
gyr <- as.matrix(df[col_gyr]) * pi / 180  # in rad/s
acc <- as.matrix(df[col_acc])
```

### 4.1 Madgwick filter

The Madgwick filter corrects the orientation integrated from the gyroscope by a gradient-descent step towards the measured direction of gravity. Its single parameter, the `gain` ($`\beta`$, default `0.033`), sets the weight of the accelerometer: a larger gain follows the accelerometer more closely, which reduces drift but lets linear accelerations of the head tilt the estimate.

```R
system.time(q_madgwick <- madgwick(gyr, acc, frequency = sr))
```

``` console
   user  system elapsed
   0.03    0.00    0.03
```

### 4.2 Extended Kalman Filter (EKF)

The EKF predicts the orientation from the gyroscope and corrects it with the accelerometer, weighting the two by their noise variances: `var_gyr` (process noise) and `var_acc` (measurement noise). We use the values of DISSeCT, chosen in [Fayat et al., 2021](https://doi.org/10.3390/s21186318) for head-mounted IMUs in rodents: `var_acc = 2e-3` and `var_gyr = 0.75`.

`frame = "NED"` sets the reference of gravity to $`(0, 0, 1)`$, which matches the accelerometer of a level head at rest ($`+1\,g`$ along $`z`$).

```R
system.time(q_ekf <- ekf(gyr, acc, frequency = sr, frame = "NED", var_acc = 2e-3, var_gyr = 0.75))
head(q_ekf, 3)
```

``` console
   user  system elapsed
  0.150   0.000   0.153
             w         x         y           z
[1,] 0.9369196 0.1086671 0.3300122 -0.03827593
[2,] 0.9166313 0.1083951 0.3824873 -0.04172639
[3,] 0.5233266 0.3221642 0.1780175 -0.76853706
```

The quaternion changes a lot between the second and third samples (a rotation of about $`100^\circ`$ about the vertical), while the direction of gravity barely changes (section 5): with a gyroscope and an accelerometer only, the filter has no information on the heading (rotation about the vertical), so its heading is arbitrary (see [`5_tilt_estimation.md`](../../../docs/5_tilt_estimation.md)).

---

## 5. Gravitational and non-gravitational acceleration

The accelerometer measures the sum of gravity and of the head's own (non-gravitational) acceleration. `gravity_in_sensor_frame()` gives, for each quaternion, the direction of gravity in the axes of the IMU, $`R(q)^\mathsf{T}\,(0, 0, 1)`$: the **gravitational acceleration** $`A_G`$ in $`g`$, which describes the tilt of the head. Subtracting it from the accelerometer gives the **non-gravitational acceleration** $`A_{nG}`$.

```R
acc_G <- list(madgwick = gravity_in_sensor_frame(q_madgwick), ekf = gravity_in_sensor_frame(q_ekf))
acc_R <- acc - acc_G$ekf  # non-gravitational acceleration, in g (EKF)
head(cbind(acc_G$ekf, acc_R), 3)
```

``` console
              x          y         z         ax          ay         az
[1,] -0.6267085 0.17836164 0.7585668 0.18950731 -0.05393390 -0.2293793
[2,] -0.7102455 0.16679709 0.6839079 0.22299554 -0.05237912 -0.2147790
[3,] -0.6815129 0.06356819 0.7290400 0.08757344 -0.09270491 -0.3226552
```

Five seconds of recording: gravitational acceleration from the EKF (solid lines) and the Madgwick filter (dashed lines), non-gravitational acceleration from the EKF, and gyroscope.

```R
rgb <- c("#D55E00", "#009E73", "#0072B2")
window <- 26001:27500  # samples 26000 to 27499 (5 s)
t <- df$time[window]
par(mfrow = c(3, 1), mar = c(3, 5, 1, 12), mgp = c(2, 0.7, 0))
matplot(t, acc_G$ekf[window, ], type = "l", lty = 1, col = rgb, ylim = c(-1.1, 1.1),
        xlab = "", ylab = expression(A[G] ~ "[g]"))
matlines(t, acc_G$madgwick[window, ], lty = 2, col = rgb)
legend("topright", inset = c(-0.16, 0), xpd = TRUE, bty = "n", col = rep(rgb, each = 2), lty = c(1, 2),
       legend = paste(rep(c("x", "y", "z"), each = 2), c("(EKF)", "(Madgwick)")))
matplot(t, acc_R[window, ], type = "l", lty = 1, col = rgb, ylim = c(-1.5, 1.5),
        xlab = "", ylab = expression(A[nG] ~ "[g]"))
abline(h = 0, lty = 2)
legend("topright", inset = c(-0.08, 0), xpd = TRUE, bty = "n", col = rgb, lty = 1, legend = c("x", "y", "z"))
matplot(t, as.matrix(df[window, col_gyr]), type = "l", lty = 1, col = rgb, ylim = c(-1000, 1000),
        xlab = "Time [s]", ylab = expression(Omega ~ "[deg/s]"))
abline(h = 0, lty = 2)
legend("topright", inset = c(-0.08, 0), xpd = TRUE, bty = "n", col = rgb, lty = 1, legend = c("x", "y", "z"))
```

<figure align="center">
  <img src="../../../pictures/ahrs_filters_example.png" alt="Gravitational and non-gravitational acceleration estimated with the EKF and the Madgwick filter." width="800" />
  <figcaption><em>Figure 1: Gravitational acceleration estimated by the EKF (solid lines) and the Madgwick filter (dashed lines), non-gravitational acceleration (EKF) and angular velocity, over 5 s of the example recording.</em></figcaption>
</figure>

To explore the whole recording, `plot_imu_dg()` draws the same three panels for one filter, interactively. It finds the quaternions among the columns and computes the gravitational and non-gravitational acceleration itself (raw acceleration in lighter colors under the gravitational acceleration):

```R
plot_imu_dg(cbind(df, q_ekf), tlim = c(85, 95))
```

---

## 6. Comparing the filters

There is no ground truth for the orientation of the head here, but one check is possible: when the head is still, the accelerometer measures gravity alone, so the estimated gravity should point in the same direction as the accelerometer. We select the samples where the angular speed is below $`15\,\text{deg/s}`$ and the norm of the acceleration within $`0.02\,g`$ of $`1\,g`$, and compute the angle between the estimated gravity and the accelerometer.

```R
angle_between <- function(u, v) {
  cos_uv <- rowSums(u * v) / (sqrt(rowSums(u^2)) * sqrt(rowSums(v^2)))
  acos(pmin(pmax(cos_uv, -1), 1)) * 180 / pi
}

still <- sqrt(rowSums(as.matrix(df[col_gyr])^2)) < 15 & abs(sqrt(rowSums(acc^2)) - 1) < 0.02
cat(sum(still), "still samples (", round(100 * mean(still), 1), "% of the recording)\n")

errors <- sapply(acc_G, function(g) quantile(angle_between(g[still, ], acc[still, ]), c(0.5, 0.9)))
round(t(errors), 2)  # median and 90th percentile, in degrees
```

``` console
219 still samples ( 0.1 % of the recording)
          50%  90%
madgwick 5.33 12.4
ekf      3.78 10.3
```

Over the whole recording, the two filters mostly agree within a few degrees. They differ more during fast movements, when the gyroscope integrates large rotations and the accelerometer also measures the linear accelerations of the head, which the two filters weigh differently:

```R
diff <- angle_between(acc_G$madgwick, acc_G$ekf)
cat("Madgwick vs EKF: median", round(median(diff), 1), "deg, 90th percentile", round(quantile(diff, 0.9), 1), "deg\n")

# Difference between the filters, by angular speed of the head (deg/s)
speed <- cut(sqrt(rowSums(as.matrix(df[col_gyr])^2)), c(0, 50, 100, 200, 400, Inf), right = FALSE)
data.frame(samples = as.vector(table(speed)), median_angle_deg = round(tapply(diff, speed, median), 1))
```

``` console
Madgwick vs EKF: median 6.2 deg, 90th percentile 16 deg
          samples median_angle_deg
[0,50)      29429              3.3
[50,100)    42078              5.2
[100,200)   56534              6.4
[200,400)   39715              8.7
[400,Inf)   12244             17.0
```

---

## 7. Notes

- **Order of the quaternions.** The filters return quaternions in the order $`(w, x, y, z)`$, as the Python package. Other software may use $`(x, y, z, w)`$ (e.g. SciPy in Python): check the order before exchanging quaternions.
- **Mahony filter.** `mahony()` takes the same inputs, and can also estimate the gyroscope bias over time (`return_bias = TRUE`).
- **Parameters.** The gain of the Madgwick filter and the variances of the EKF trade the drift of the gyroscope against the sensitivity to linear accelerations. The values used here are those of the `ahrs` package (Madgwick) and of Fayat et al., 2021 (EKF).
- **In one step from a recording file.** `load_imu()` can subtract the offsets, align the reference frame and run a filter, with the settings used here: `load_imu(fname, offsets = offsets, apply_filter = TRUE)` (EKF; `filter_type = "madgwick"` or `"mahony"` for the other filters). It adds the quaternions (`qw, qx, qy, qz`), the gravitational acceleration (`ax_G, ay_G, az_G`) and the non-gravitational acceleration (`ax_R, ay_R, az_R`) as columns, which `plot_imu_dg()` shows directly.
- **Plotting the output of a filter.** `plot_imu_dg()` handles the attitude estimation step for you. Given quaternions only (columns `qw, qx, qy, qz` or `w, x, y, z`, as returned by the filters), it computes the gravitational and non-gravitational acceleration itself; given gravitational and non-gravitational acceleration columns (`ax_G`/`ax_R`, `AGx`/`AnGx`, ...), it plots them, and ignores the quaternions if both are present, as in the output of `load_imu(..., apply_filter = TRUE)`. For example, for the Madgwick filter: `plot_imu_dg(cbind(df, q_madgwick), tlim = c(85, 95))`. Without any of these columns, it plots the raw acceleration and the angular velocity in two panels.
