# Two-Motor IMU Calibration: Generating Pitch-Roll Angle Pairs

## 1. Setup Overview

This workflow drives a **two-motor rig** to orient an **inertial measurement unit (IMU)** across a sequence of static tilt poses so accelerometer offsets (and optionally axis stretch factors) can be estimated from stationary holds. Each motor steps through a series of pitch and roll angles while the IMU pauses between moves, letting `compute_offsets()`, `acc_offset_optim()`, and `acc_offset_stretch_optim()` fit the sensor biases from static accelerometer readings.

For the full mathematical framework, see [`math_framework.md`](../../docs/math_framework.md), including:

* [Gravity-norm constraint and sensor bias model](../../docs/math_framework.md#1-gravity-norm-constraint-and-sensor-bias-model)
* [Conventions](../../docs/math_framework.md#2-conventions)
* [Two-step rotation sequence](../../docs/math_framework.md#3-two-step-rotation-sequence)
* [Forward and inverse pitch-roll kinematics](../../docs/math_framework.md#4-forward-and-inverse-pitch-roll-kinematics)

---

## 2. Step 1: Load Rotation and Target-Sampling Functions

Start by defining the core helper functions (or sourcing them from `analysis/r/R/`):

* `rot_y(theta)` and `rot_x(phi)`: Build 3x3 right-handed rotation matrices for pitch about `+Y` and roll about `+X` (see [Right-handed rotation matrices](../../docs/math_framework.md#41-right-handed-rotation-matrices)).
* `angles_from_target(p)`: Normalizes a 3D target vector `p`, clamps `x` to `[-1, 1]` to avoid `asin()` domain errors, computes the corresponding pitch (`theta`) and roll (`phi`) angle pair, and sets `phi = 0` at the `+/-X` poles (see [Forward and inverse pitch-roll kinematics](../../docs/math_framework.md#4-forward-and-inverse-pitch-roll-kinematics)).
* `fibonacci_sphere(n)`: Generates `n` evenly spaced unit vectors on the sphere using the golden angle (`pi * (3 - sqrt(5))`) (see [Fibonacci sphere pose sampling](../../docs/math_framework.md#4-fibonacci-sphere-pose-sampling-1)).

```r
# Construct a 3x3 right-handed pitch rotation matrix R_y(theta) about the +Y axis.
# Note: matrix() in R fills column-by-column by default, so the 3 columns are:
# col 1 = (cos(theta), 0, sin(theta))^T, col 2 = (0, 1, 0)^T, col 3 = (-sin(theta), 0, cos(theta))^T.
rot_y <- function(theta) {
  matrix(c(
     cos(theta), 0, -sin(theta),
     0,          1,  0,
     sin(theta), 0,  cos(theta)
  ), nrow = 3, ncol = 3)
}

# Construct a 3x3 right-handed roll rotation matrix R_x(phi) about the +X axis.
# Filled column-by-column: col 1 = (1, 0, 0)^T, col 2 = (0, cos(phi), -sin(phi))^T,
# col 3 = (0, sin(phi), cos(phi))^T.
rot_x <- function(phi) {
  matrix(c(
    1,  0,        0,
    0,  cos(phi), sin(phi),
    0, -sin(phi), cos(phi)
  ), nrow = 3, ncol = 3)
}

angles_from_target <- function(p, tol = 1e-12) {
  # Coerce `p` to a plain numeric vector so matrix/arithmetic ops behave consistently
  p <- as.numeric(p)

  # Reject non-3D inputs or missing values early before computing norms
  if (length(p) != 3 || any(is.na(p))) {
    stop("`p` must be a numeric vector of length 3.")
  }

  # Compute Euclidean length of `p` to normalize onto the unit sphere
  norm_p <- sqrt(sum(p^2))

  # Guard against division by zero if a zero or near-zero vector is supplied
  if (norm_p < tol) {
    stop("`p` cannot be the zero vector.")
  }

  # Unit destination vector `p` = (x, y, z)^T on the unit sphere
  p <- p / norm_p

  # Clamp p[1] (the x-coordinate) to [-1, 1] to prevent NaN from floating-point rounding in asin()
  x <- max(-1, min(1, p[1]))

  # Solve for pitch angle theta in [-pi/2, pi/2] from x = sin(theta)
  theta <- asin(x)

  # Solve for roll angle phi in [-pi, pi] from y = -cos(theta)*sin(phi) and z = cos(theta)*cos(phi).
  # At the +/-X poles (|x| ~ 1, cos(theta) ~ 0), roll around X leaves the point unchanged, so phi = 0.
  phi <- if (abs(abs(x) - 1) < tol) 0 else atan2(-p[2], p[3])

  c(theta = theta, phi = phi)
}

# Generate N approximately evenly-distributed points on the unit sphere
# using a Fibonacci spiral lattice
fibonacci_sphere <- function(n) {
  if (!is.numeric(n) || length(n) != 1 || n < 1) {
    stop("`n` must be a positive integer.")
  }
  n <- as.integer(n)
  if (n == 1L) {
    return(matrix(c(0, 0, 1), nrow = 1, ncol = 3,
                  dimnames = list("pose_1", c("x", "y", "z"))))
  }

  golden_angle <- pi * (3 - sqrt(5))
  idx <- seq.int(0L, n - 1L)

  z <- 1 - 2 * idx / (n - 1)
  radius_xy <- sqrt(pmax(0, 1 - z^2))
  azim <- golden_angle * idx

  x <- radius_xy * cos(azim)
  y <- radius_xy * sin(azim)

  pts <- cbind(x = x, y = y, z = z)
  rownames(pts) <- paste0("pose_", seq_len(n))
  pts
}
```

---

## 3. Step 2: Generate Target Directions and Build the Pitch-Roll Schedule

Choose how many static orientations (`N_poses`) the rig will visit, generate candidate target vectors with `fibonacci_sphere()`, and pass them to `generate_calibration_poses()` to obtain the sequence of pitch-roll angle pairs along with the stationary hold duration (`hold_sec`). For the underlying pose and rotation conventions, see [Conventions](../../docs/math_framework.md#2-conventions) and [Two-step rotation sequence](../../docs/math_framework.md#3-two-step-rotation-sequence).

Inspect `g_imu_x`, `g_imu_y`, `g_imu_z`, `theta_deg`, `phi_deg`, and `g_imu_err` to verify that every target pose maps to a valid pitch-roll pair with low round-trip error before sending commands to the motors.

```r
# N_poses <- 24
# cal_targets <- fibonacci_sphere(N_poses)
#
# schedule <- generate_calibration_poses(
#   g_imu_targets = cal_targets,
#   g_world = c(0, 0, 1),
#   hold_sec = 4
# )
#
# print(round(schedule[, c("pose_id", "g_imu_x", "g_imu_y", "g_imu_z",
#                         "theta_deg", "phi_deg", "hold_sec", "g_imu_err")], 3))
```

---

## 4. Step 3: Simulate Static Readings and Run Offset Optimization

Before running on hardware—or to benchmark solver accuracy at a given noise level—simulate stationary accelerometer means (`avals`) across the scheduled pitch-roll poses by adding a known offset vector (`true_offset`) and Gaussian noise to each target direction. Then call `optim()` with `acc_offset_optim()` to recover the bias vector and compare `estimated_offset` against `true_offset`. See [Gravity-norm constraint and sensor bias model](../../docs/math_framework.md#1-gravity-norm-constraint-and-sensor-bias-model) for the bias model and norm objective.

```r
# set.seed(123)
# true_offset <- c(ax = 0.04, ay = -0.03, az = 0.02)
# noise_sd <- 0.002
#
# # Observed static mean acceleration during each stationary hold:
# # a_meas = g_imu + true_offset + noise, where g_imu = (0, 0, 1) when upright
# avals <- data.frame(
#   ax = schedule$g_imu_x + true_offset["ax"] + rnorm(nrow(schedule), 0, noise_sd),
#   ay = schedule$g_imu_y + true_offset["ay"] + rnorm(nrow(schedule), 0, noise_sd),
#   az = schedule$g_imu_z + true_offset["az"] + rnorm(nrow(schedule), 0, noise_sd)
# )
#
# acc_offset_optim <- function(data, par) {
#   with(data, sum(abs(sqrt((ax - par[1])^2 + (ay - par[2])^2 + (az - par[3])^2) - 1)))
# }
#
# fit <- optim(par = c(0, 0, 0), fn = acc_offset_optim, data = avals)
#
# comparison <- rbind(
#   true_offset = true_offset,
#   estimated_offset = setNames(fit$par, c("ax", "ay", "az")),
#   abs_error = abs(true_offset - fit$par)
# )
# round(comparison, 5)
```