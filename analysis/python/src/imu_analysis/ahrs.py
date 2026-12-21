"""Attitude estimation filters (Madgwick, Mahony, EKF) accelerated with Numba.

Numba ports of the IMU (gyroscope + accelerometer) versions of three attitude
estimators of the `ahrs` package, version 0.4.0
(https://github.com/Mayitzin/ahrs), by Mario Garcia. The equations, default
parameters and output conventions are those of `ahrs` 0.4.0, and the results
match it to floating-point precision (see tests/test_ahrs.py); the Numba
versions run about 30 to 900 times faster.

Conventions (as in `ahrs`):

- Quaternions are ``(w, x, y, z)``, one row per sample (array of shape (n, 4)).
- Row 0 is the initial orientation: `acc2q` of the first accelerometer sample,
  unless `q0` is given. Row ``t`` (t >= 1) updates row ``t - 1`` with
  gyroscope and accelerometer sample ``t``.
- Gyroscope data in **rad/s** (`load_imu` returns deg/s: use ``np.radians``).
  Accelerometer data in any unit (only its direction is used).
- Reference frame NED by default: a sensor at rest and level reads
  ``acc ~ (0, 0, +1) g``, as the IMU data of this project.

Use `gravity_in_sensor_frame` to get the estimated gravity direction (tilt)
from the quaternions.

The `ahrs` package is distributed under the following license, which applies
to the parts of this module derived from it:

    The MIT License (MIT)

    Copyright (c) 2019-2020, Mario García.

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

References
----------
- Madgwick, S. O. H., Harrison, A. J. L., Vaidyanathan, R. (2011). Estimation
  of IMU and MARG orientation using a gradient descent algorithm. IEEE
  International Conference on Rehabilitation Robotics.
- Mahony, R., Hamel, T., Pflimlin, J.-M. (2008). Nonlinear complementary
  filters on the special orthogonal group. IEEE Transactions on Automatic
  Control, 53(5), 1203-1218.
- Sabatini, A. M. (2011). Kalman-filter-based orientation determination using
  inertial/magnetic sensors: observability analysis and performance
  evaluation. Sensors, 11(10), 9182-9206.
"""

import math

import numpy as np
from numba import njit

__all__ = ["acc2q", "ekf", "gravity_in_sensor_frame", "madgwick", "mahony"]


# Input handling ----


def acc2q(acc: np.ndarray) -> np.ndarray:
    """Initial quaternion from one accelerometer sample (roll and pitch; yaw = 0).

    Same as `ahrs.common.orientation.acc2q`. Returns the identity quaternion
    ``(1, 0, 0, 0)`` if the sample has zero norm.

    Parameters
    ----------
    acc : array-like of shape (3,)
        Accelerometer sample.

    Returns
    -------
    numpy.ndarray of shape (4,)
        Unit quaternion ``(w, x, y, z)``.
    """
    a = np.asarray(acc, dtype=float)
    if a.shape != (3,):
        raise ValueError("`acc` must be a single sample of shape (3,).")
    a_norm = np.linalg.norm(a)
    if a_norm == 0:
        return np.array([1.0, 0.0, 0.0, 0.0])
    ax, ay, az = a / a_norm
    ex = np.arctan2(ay, az)
    ey = np.arctan2(-ax, np.sqrt(ay**2 + az**2))
    cx2, sx2 = np.cos(ex / 2.0), np.sin(ex / 2.0)
    cy2, sy2 = np.cos(ey / 2.0), np.sin(ey / 2.0)
    q = np.array([cx2 * cy2, sx2 * cy2, cx2 * sy2, -sx2 * sy2])
    return q / np.linalg.norm(q)


def _prepare(gyr, acc, frequency, q0):
    """Validate inputs; return contiguous float arrays, time step and initial quaternion."""
    gyr = np.ascontiguousarray(gyr, dtype=float)
    acc = np.ascontiguousarray(acc, dtype=float)
    if gyr.ndim != 2 or gyr.shape[1] != 3 or acc.shape != gyr.shape:
        raise ValueError("`gyr` and `acc` must both have shape (n, 3) with the same n.")
    if gyr.shape[0] == 0:
        raise ValueError("`gyr` and `acc` must contain at least one sample.")
    if not (np.all(np.isfinite(gyr)) and np.all(np.isfinite(acc))):
        raise ValueError("`gyr` and `acc` must not contain NaN or infinite values.")
    if not (np.isscalar(frequency) and np.isfinite(frequency) and frequency > 0):
        raise ValueError("`frequency` must be a positive number (sampling rate in Hz).")
    if q0 is None:
        q0 = acc2q(acc[0])
    else:
        q0 = np.asarray(q0, dtype=float)
        if q0.shape != (4,) or not np.all(np.isfinite(q0)) or np.linalg.norm(q0) == 0:
            raise ValueError("`q0` must be a nonzero quaternion of shape (4,).")
        q0 = q0 / np.linalg.norm(q0)
    return gyr, acc, 1.0 / float(frequency), q0


# Public filters ----


def madgwick(
    gyr: np.ndarray,
    acc: np.ndarray,
    frequency: float,
    gain: float = 0.033,
    q0: np.ndarray | None = None,
) -> np.ndarray:
    """Madgwick's gradient-descent orientation filter (IMU version).

    Numba port of `ahrs.filters.Madgwick` (0.4.0) with gyroscope and
    accelerometer data.

    Parameters
    ----------
    gyr : array-like of shape (n, 3)
        Angular velocity in rad/s.
    acc : array-like of shape (n, 3)
        Acceleration (only its direction is used).
    frequency : float
        Sampling rate in Hz.
    gain : float, default=0.033
        Filter gain (beta): weight of the accelerometer correction. The
        default is the one recommended for IMU data in Madgwick (2011).
    q0 : array-like of shape (4,), optional
        Initial quaternion ``(w, x, y, z)``. Defaults to `acc2q(acc[0])`.

    Returns
    -------
    numpy.ndarray of shape (n, 4)
        Unit quaternions ``(w, x, y, z)``, one per sample.
    """
    gyr, acc, dt, q0 = _prepare(gyr, acc, frequency, q0)
    return _madgwick_imu(gyr, acc, q0, float(gain), dt)


def mahony(
    gyr: np.ndarray,
    acc: np.ndarray,
    frequency: float,
    k_P: float = 1.0,
    k_I: float = 0.3,
    q0: np.ndarray | None = None,
    b0: np.ndarray | None = None,
    return_bias: bool = False,
) -> np.ndarray | tuple[np.ndarray, np.ndarray]:
    """Mahony's nonlinear complementary filter with gyroscope bias estimation (IMU version).

    Numba port of `ahrs.filters.Mahony` (0.4.0) with gyroscope and
    accelerometer data.

    Parameters
    ----------
    gyr : array-like of shape (n, 3)
        Angular velocity in rad/s.
    acc : array-like of shape (n, 3)
        Acceleration (only its direction is used).
    frequency : float
        Sampling rate in Hz.
    k_P : float, default=1.0
        Proportional gain of the accelerometer correction.
    k_I : float, default=0.3
        Integral gain (gyroscope bias estimation).
    q0 : array-like of shape (4,), optional
        Initial quaternion ``(w, x, y, z)``. Defaults to `acc2q(acc[0])`.
    b0 : array-like of shape (3,), optional
        Initial gyroscope bias estimate in rad/s. Defaults to zero. For
        example, the gyroscope offsets from `compute_offsets`, converted to
        rad/s.
    return_bias : bool, default=False
        If True, also return the gyroscope bias estimate at each sample.

    Returns
    -------
    Q : numpy.ndarray of shape (n, 4)
        Unit quaternions ``(w, x, y, z)``, one per sample.
    bias : numpy.ndarray of shape (n, 3)
        Only if `return_bias` is True: gyroscope bias estimate ``b`` in rad/s
        after each sample (row 0 is `b0`). The filter subtracts ``b`` from the
        gyroscope readings.

    Notes
    -----
    The integral term accumulates the error between measured and estimated
    gravity directions: ``b <- b - k_I * e * dt``, with ``e = acc x v``. A
    constant gyroscope bias makes the estimate tilt steadily, so ``e`` keeps
    its sign and ``b`` grows until it cancels the bias. ``e`` is always
    perpendicular to gravity, so at any moment only the bias components that
    cause tilt errors are corrected; the component about the vertical axis is
    corrected only as the sensor tilts (different axes becoming horizontal).
    ``b`` also absorbs sustained linear accelerations, so it is an estimate,
    not a measurement, of the bias.
    """
    gyr, acc, dt, q0 = _prepare(gyr, acc, frequency, q0)
    b0 = np.zeros(3) if b0 is None else np.asarray(b0, dtype=float)
    if b0.shape != (3,) or not np.all(np.isfinite(b0)):
        raise ValueError("`b0` must be a finite array of shape (3,).")
    Q, bias = _mahony_imu(gyr, acc, q0, float(k_P), float(k_I), b0, dt)
    return (Q, bias) if return_bias else Q


def ekf(
    gyr: np.ndarray,
    acc: np.ndarray,
    frequency: float,
    var_gyr: float = 0.3**2,
    var_acc: float = 0.5**2,
    P0: np.ndarray | None = None,
    q0: np.ndarray | None = None,
    frame: str = "NED",
) -> np.ndarray:
    """Extended Kalman filter for orientation (IMU version).

    Numba port of `ahrs.filters.EKF` (0.4.0) with gyroscope and accelerometer
    data: the quaternion is the state, the gyroscope drives the prediction and
    the normalized accelerometer is the measurement.

    Parameters
    ----------
    gyr : array-like of shape (n, 3)
        Angular velocity in rad/s.
    acc : array-like of shape (n, 3)
        Acceleration (only its direction is used).
    frequency : float
        Sampling rate in Hz.
    var_gyr : float, default=0.09
        Gyroscope noise variance (process noise).
    var_acc : float, default=0.25
        Accelerometer noise variance (measurement noise).
    P0 : array-like of shape (4, 4), optional
        Initial state covariance. Defaults to the identity matrix.
    q0 : array-like of shape (4,), optional
        Initial quaternion ``(w, x, y, z)``. Defaults to `acc2q(acc[0])`.
    frame : {"NED", "ENU"}, default="NED"
        Reference frame. Sets the gravity reference to ``(0, 0, 1)`` (NED)
        or ``(0, 0, -1)`` (ENU), as in `ahrs` 0.4.0.

    Returns
    -------
    numpy.ndarray of shape (n, 4)
        Unit quaternions ``(w, x, y, z)``, one per sample.
    """
    gyr, acc, dt, q0 = _prepare(gyr, acc, frequency, q0)
    if frame.upper() not in ("NED", "ENU"):
        raise ValueError("`frame` must be 'NED' or 'ENU'.")
    a_ref = np.array([0.0, 0.0, 1.0]) if frame.upper() == "NED" else np.array([0.0, 0.0, -1.0])
    P0 = np.eye(4) if P0 is None else np.asarray(P0, dtype=float)
    if P0.shape != (4, 4) or not np.all(np.isfinite(P0)):
        raise ValueError("`P0` must be a finite array of shape (4, 4).")
    for name, value in (("var_gyr", var_gyr), ("var_acc", var_acc)):
        if not (np.isscalar(value) and np.isfinite(value) and value > 0):
            raise ValueError(f"`{name}` must be a positive number.")
    return _ekf_imu(gyr, acc, q0, float(var_gyr), float(var_acc), np.ascontiguousarray(P0), a_ref, dt)


def gravity_in_sensor_frame(Q: np.ndarray) -> np.ndarray:
    """Direction of the gravity reference in the sensor frame, for each quaternion.

    Computes ``R(q)^T @ (0, 0, 1)``, the unit vector that a level sensor at rest
    would measure with its accelerometer (NED frame, as in this project).

    Parameters
    ----------
    Q : array-like of shape (n, 4) or (4,)
        Quaternions ``(w, x, y, z)`` (normalized internally).

    Returns
    -------
    numpy.ndarray of shape (n, 3) or (3,)
        Unit vectors, in the same shape as the input rows.
    """
    Q = np.asarray(Q, dtype=float)
    single = Q.ndim == 1
    Q = np.atleast_2d(Q)
    if Q.shape[1] != 4:
        raise ValueError("`Q` must have shape (n, 4) or (4,).")
    Q = Q / np.linalg.norm(Q, axis=1, keepdims=True)
    w, x, y, z = Q.T
    g = np.column_stack([2.0 * (x * z - w * y), 2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y)])
    return g[0] if single else g


# Numba kernels ----


@njit(cache=True)
def _madgwick_imu(gyr, acc, q0, gain, dt):
    n = gyr.shape[0]
    Q = np.empty((n, 4))
    Q[0] = q0
    for t in range(1, n):
        q0_, q1_, q2_, q3_ = Q[t - 1, 0], Q[t - 1, 1], Q[t - 1, 2], Q[t - 1, 3]
        gx, gy, gz = gyr[t, 0], gyr[t, 1], gyr[t, 2]
        if gx == 0.0 and gy == 0.0 and gz == 0.0:
            Q[t] = Q[t - 1]
            continue
        # Rate of change from the gyroscope: 0.5 * q x (0, gyr)
        d0 = 0.5 * (-q1_ * gx - q2_ * gy - q3_ * gz)
        d1 = 0.5 * (q0_ * gx + q2_ * gz - q3_ * gy)
        d2 = 0.5 * (q0_ * gy - q1_ * gz + q3_ * gx)
        d3 = 0.5 * (q0_ * gz + q1_ * gy - q2_ * gx)
        ax, ay, az = acc[t, 0], acc[t, 1], acc[t, 2]
        a_norm = math.sqrt(ax * ax + ay * ay + az * az)
        if a_norm > 0.0:
            ax /= a_norm
            ay /= a_norm
            az /= a_norm
            qn = math.sqrt(q0_ * q0_ + q1_ * q1_ + q2_ * q2_ + q3_ * q3_)
            qw, qx, qy, qz = q0_ / qn, q1_ / qn, q2_ / qn, q3_ / qn
            # Objective function f and gradient J^T f (Madgwick 2011, eqs. 25-34)
            f0 = 2.0 * (qx * qz - qw * qy) - ax
            f1 = 2.0 * (qw * qx + qy * qz) - ay
            f2 = 2.0 * (0.5 - qx * qx - qy * qy) - az
            if f0 != 0.0 or f1 != 0.0 or f2 != 0.0:
                s0 = -2.0 * qy * f0 + 2.0 * qx * f1
                s1 = 2.0 * qz * f0 + 2.0 * qw * f1 - 4.0 * qx * f2
                s2 = -2.0 * qw * f0 + 2.0 * qz * f1 - 4.0 * qy * f2
                s3 = 2.0 * qx * f0 + 2.0 * qy * f1
                s_norm = math.sqrt(s0 * s0 + s1 * s1 + s2 * s2 + s3 * s3)
                d0 -= gain * s0 / s_norm
                d1 -= gain * s1 / s_norm
                d2 -= gain * s2 / s_norm
                d3 -= gain * s3 / s_norm
        w = q0_ + d0 * dt
        x = q1_ + d1 * dt
        y = q2_ + d2 * dt
        z = q3_ + d3 * dt
        r = math.sqrt(w * w + x * x + y * y + z * z)
        Q[t, 0], Q[t, 1], Q[t, 2], Q[t, 3] = w / r, x / r, y / r, z / r
    return Q


@njit(cache=True)
def _mahony_imu(gyr, acc, q0, k_P, k_I, b0, dt):
    n = gyr.shape[0]
    Q = np.empty((n, 4))
    Q[0] = q0
    B = np.empty((n, 3))
    B[0] = b0
    b = b0.copy()
    for t in range(1, n):
        gx, gy, gz = gyr[t, 0], gyr[t, 1], gyr[t, 2]
        if gx == 0.0 and gy == 0.0 and gz == 0.0:
            Q[t] = Q[t - 1]
            B[t] = b
            continue
        qn = math.sqrt(Q[t - 1, 0] ** 2 + Q[t - 1, 1] ** 2 + Q[t - 1, 2] ** 2 + Q[t - 1, 3] ** 2)
        qw, qx, qy, qz = Q[t - 1, 0] / qn, Q[t - 1, 1] / qn, Q[t - 1, 2] / qn, Q[t - 1, 3] / qn
        ax, ay, az = acc[t, 0], acc[t, 1], acc[t, 2]
        a_norm = math.sqrt(ax * ax + ay * ay + az * az)
        if a_norm > 0.0:
            ax /= a_norm
            ay /= a_norm
            az /= a_norm
            # Expected gravity direction R^T (0, 0, 1) and error acc x v_a
            vx = 2.0 * (qx * qz - qw * qy)
            vy = 2.0 * (qw * qx + qy * qz)
            vz = 1.0 - 2.0 * (qx * qx + qy * qy)
            ex = ay * vz - az * vy
            ey = az * vx - ax * vz
            ez = ax * vy - ay * vx
            # Gyroscope bias (integral term) and corrected angular velocity
            b[0] -= k_I * ex * dt
            b[1] -= k_I * ey * dt
            b[2] -= k_I * ez * dt
            gx = gx - b[0] + k_P * ex
            gy = gy - b[1] + k_P * ey
            gz = gz - b[2] + k_P * ez
        # q += 0.5 * q x (0, omega) * dt
        w = qw + 0.5 * (-qx * gx - qy * gy - qz * gz) * dt
        x = qx + 0.5 * (qw * gx + qy * gz - qz * gy) * dt
        y = qy + 0.5 * (qw * gy - qx * gz + qz * gx) * dt
        z = qz + 0.5 * (qw * gz + qx * gy - qy * gx) * dt
        r = math.sqrt(w * w + x * x + y * y + z * z)
        Q[t, 0], Q[t, 1], Q[t, 2], Q[t, 3] = w / r, x / r, y / r, z / r
        B[t] = b
    return Q, B


@njit(cache=True)
def _ekf_imu(gyr, acc, q0, var_gyr, var_acc, P0, a_ref, dt):
    n = gyr.shape[0]
    Q = np.empty((n, 4))
    Q[0] = q0
    P = P0.copy()
    I4 = np.eye(4)
    R = var_acc * np.eye(3)
    r = a_ref
    for t in range(1, n):
        q = Q[t - 1].copy()
        w = gyr[t]
        a = acc[t]
        a_norm = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
        if a_norm == 0.0:
            Q[t] = q
            continue
        z = a / a_norm
        # Prediction: q_t = (I + dt/2 Omega(w)) q, F = df/dq
        Om = np.array([
            [0.0, -w[0], -w[1], -w[2]],
            [w[0], 0.0, w[2], -w[1]],
            [w[1], -w[2], 0.0, w[0]],
            [w[2], w[1], -w[0], 0.0],
        ])
        F = I4 + 0.5 * dt * Om
        qt = F @ q
        # Process noise: Q_t = var_gyr * W W^T, with W = df/dw
        W = np.empty((4, 3))
        W[0, 0], W[0, 1], W[0, 2] = -q[1], -q[2], -q[3]
        W[1, 0], W[1, 1], W[1, 2] = q[0], -q[3], q[2]
        W[2, 0], W[2, 1], W[2, 2] = q[3], q[0], -q[1]
        W[3, 0], W[3, 1], W[3, 2] = -q[2], q[1], q[0]
        W *= 0.5 * dt
        Pt = F @ P @ F.T + var_gyr * (W @ W.T)
        # Expected measurement h(q_t) = R(q_t)^T a_ref and innovation
        qn = qt / math.sqrt(qt[0] ** 2 + qt[1] ** 2 + qt[2] ** 2 + qt[3] ** 2)
        qw, qx, qy, qz = qn[0], qn[1], qn[2], qn[3]
        C = np.array([
            [1.0 - 2.0 * (qy * qy + qz * qz), 2.0 * (qx * qy + qw * qz), 2.0 * (qx * qz - qw * qy)],
            [2.0 * (qx * qy - qw * qz), 1.0 - 2.0 * (qx * qx + qz * qz), 2.0 * (qw * qx + qy * qz)],
            [2.0 * (qx * qz + qw * qy), 2.0 * (qy * qz - qw * qx), 1.0 - 2.0 * (qx * qx + qy * qy)],
        ])
        v = z - C @ r
        # Measurement Jacobian H = dh/dq at q_t (ahrs 0.4.0)
        qw, qx, qy, qz = qt[0], qt[1], qt[2], qt[3]
        H = 2.0 * np.array([
            [r[0] * qw + r[1] * qz - r[2] * qy, r[0] * qx + r[1] * qy + r[2] * qz,
             -r[0] * qy + r[1] * qx - r[2] * qw, -r[0] * qz + r[1] * qw + r[2] * qx],
            [-r[0] * qz + r[1] * qw + r[2] * qx, r[0] * qy - r[1] * qx + r[2] * qw,
             r[0] * qx + r[1] * qy + r[2] * qz, -r[0] * qw - r[1] * qz + r[2] * qy],
            [r[0] * qy - r[1] * qx + r[2] * qw, r[0] * qz - r[1] * qw - r[2] * qx,
             r[0] * qw + r[1] * qz - r[2] * qy, r[0] * qx + r[1] * qy + r[2] * qz],
        ])
        # Correction
        S = H @ Pt @ H.T + R
        K = Pt @ H.T @ np.linalg.inv(S)
        P = (I4 - K @ H) @ Pt
        q = qt + K @ v
        Q[t] = q / math.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2 + q[3] ** 2)
    return Q
