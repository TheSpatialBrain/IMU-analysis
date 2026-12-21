// Attitude estimation filters (Madgwick, Mahony, EKF) for gyroscope + accelerometer data.
//
// C++ ports of the IMU versions of three attitude estimators of the `ahrs`
// Python package, version 0.4.0 (https://github.com/Mayitzin/ahrs), by Mario
// Garcia, with the same equations, default parameters and conventions. The
// R wrappers (R/ahrs.R) validate the inputs and document the conventions; the
// results match ahrs 0.4.0 to floating-point precision (tests/testthat/test-ahrs.R).
//
// The `ahrs` package is distributed under the following license, which applies
// to the parts of this file derived from it:
//
//   The MIT License (MIT)
//
//   Copyright (c) 2019-2020, Mario García.
//
//   Permission is hereby granted, free of charge, to any person obtaining a copy
//   of this software and associated documentation files (the "Software"), to deal
//   in the Software without restriction, including without limitation the rights
//   to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
//   copies of the Software, and to permit persons to whom the Software is
//   furnished to do so, subject to the following conditions:
//
//   The above copyright notice and this permission notice shall be included in all
//   copies or substantial portions of the Software.
//
//   THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
//   IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
//   FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
//   AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
//   LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
//   OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
//   SOFTWARE.

#include <Rcpp.h>
#include <cmath>
using namespace Rcpp;

// Madgwick (IMU) -------------------------------------------------------------

// [[Rcpp::export(rng = false)]]
NumericMatrix madgwick_imu_cpp(const NumericMatrix& gyr, const NumericMatrix& acc,
                               const NumericVector& q0, double gain, double dt) {
  const int n = gyr.nrow();
  NumericMatrix Q(n, 4);
  for (int i = 0; i < 4; ++i) Q(0, i) = q0[i];
  for (int t = 1; t < n; ++t) {
    double q0_ = Q(t - 1, 0), q1_ = Q(t - 1, 1), q2_ = Q(t - 1, 2), q3_ = Q(t - 1, 3);
    const double gx = gyr(t, 0), gy = gyr(t, 1), gz = gyr(t, 2);
    if (gx == 0.0 && gy == 0.0 && gz == 0.0) {
      for (int i = 0; i < 4; ++i) Q(t, i) = Q(t - 1, i);
      continue;
    }
    // Rate of change from the gyroscope: 0.5 * q x (0, gyr)
    double d0 = 0.5 * (-q1_ * gx - q2_ * gy - q3_ * gz);
    double d1 = 0.5 * (q0_ * gx + q2_ * gz - q3_ * gy);
    double d2 = 0.5 * (q0_ * gy - q1_ * gz + q3_ * gx);
    double d3 = 0.5 * (q0_ * gz + q1_ * gy - q2_ * gx);
    double ax = acc(t, 0), ay = acc(t, 1), az = acc(t, 2);
    const double a_norm = std::sqrt(ax * ax + ay * ay + az * az);
    if (a_norm > 0.0) {
      ax /= a_norm; ay /= a_norm; az /= a_norm;
      const double qn = std::sqrt(q0_ * q0_ + q1_ * q1_ + q2_ * q2_ + q3_ * q3_);
      const double qw = q0_ / qn, qx = q1_ / qn, qy = q2_ / qn, qz = q3_ / qn;
      // Objective function f and gradient J^T f (Madgwick 2011, eqs. 25-34)
      const double f0 = 2.0 * (qx * qz - qw * qy) - ax;
      const double f1 = 2.0 * (qw * qx + qy * qz) - ay;
      const double f2 = 2.0 * (0.5 - qx * qx - qy * qy) - az;
      if (f0 != 0.0 || f1 != 0.0 || f2 != 0.0) {
        const double s0 = -2.0 * qy * f0 + 2.0 * qx * f1;
        const double s1 = 2.0 * qz * f0 + 2.0 * qw * f1 - 4.0 * qx * f2;
        const double s2 = -2.0 * qw * f0 + 2.0 * qz * f1 - 4.0 * qy * f2;
        const double s3 = 2.0 * qx * f0 + 2.0 * qy * f1;
        const double s_norm = std::sqrt(s0 * s0 + s1 * s1 + s2 * s2 + s3 * s3);
        d0 -= gain * s0 / s_norm;
        d1 -= gain * s1 / s_norm;
        d2 -= gain * s2 / s_norm;
        d3 -= gain * s3 / s_norm;
      }
    }
    const double w = q0_ + d0 * dt, x = q1_ + d1 * dt, y = q2_ + d2 * dt, z = q3_ + d3 * dt;
    const double r = std::sqrt(w * w + x * x + y * y + z * z);
    Q(t, 0) = w / r; Q(t, 1) = x / r; Q(t, 2) = y / r; Q(t, 3) = z / r;
  }
  return Q;
}

// Mahony (IMU) with gyroscope bias estimation --------------------------------

// [[Rcpp::export(rng = false)]]
List mahony_imu_cpp(const NumericMatrix& gyr, const NumericMatrix& acc, const NumericVector& q0,
                    double k_P, double k_I, const NumericVector& b0, double dt) {
  const int n = gyr.nrow();
  NumericMatrix Q(n, 4), B(n, 3);
  for (int i = 0; i < 4; ++i) Q(0, i) = q0[i];
  double b[3] = {b0[0], b0[1], b0[2]};
  for (int i = 0; i < 3; ++i) B(0, i) = b[i];
  for (int t = 1; t < n; ++t) {
    double gx = gyr(t, 0), gy = gyr(t, 1), gz = gyr(t, 2);
    if (gx == 0.0 && gy == 0.0 && gz == 0.0) {
      for (int i = 0; i < 4; ++i) Q(t, i) = Q(t - 1, i);
      for (int i = 0; i < 3; ++i) B(t, i) = b[i];
      continue;
    }
    const double qn = std::sqrt(Q(t - 1, 0) * Q(t - 1, 0) + Q(t - 1, 1) * Q(t - 1, 1) +
                                Q(t - 1, 2) * Q(t - 1, 2) + Q(t - 1, 3) * Q(t - 1, 3));
    const double qw = Q(t - 1, 0) / qn, qx = Q(t - 1, 1) / qn, qy = Q(t - 1, 2) / qn, qz = Q(t - 1, 3) / qn;
    double ax = acc(t, 0), ay = acc(t, 1), az = acc(t, 2);
    const double a_norm = std::sqrt(ax * ax + ay * ay + az * az);
    if (a_norm > 0.0) {
      ax /= a_norm; ay /= a_norm; az /= a_norm;
      // Expected gravity direction R^T (0, 0, 1) and error e = acc x v
      const double vx = 2.0 * (qx * qz - qw * qy);
      const double vy = 2.0 * (qw * qx + qy * qz);
      const double vz = 1.0 - 2.0 * (qx * qx + qy * qy);
      const double ex = ay * vz - az * vy;
      const double ey = az * vx - ax * vz;
      const double ez = ax * vy - ay * vx;
      // Gyroscope bias (integral term) and corrected angular velocity
      b[0] -= k_I * ex * dt;
      b[1] -= k_I * ey * dt;
      b[2] -= k_I * ez * dt;
      gx = gx - b[0] + k_P * ex;
      gy = gy - b[1] + k_P * ey;
      gz = gz - b[2] + k_P * ez;
    }
    // q += 0.5 * q x (0, omega) * dt
    const double w = qw + 0.5 * (-qx * gx - qy * gy - qz * gz) * dt;
    const double x = qx + 0.5 * (qw * gx + qy * gz - qz * gy) * dt;
    const double y = qy + 0.5 * (qw * gy - qx * gz + qz * gx) * dt;
    const double z = qz + 0.5 * (qw * gz + qx * gy - qy * gx) * dt;
    const double r = std::sqrt(w * w + x * x + y * y + z * z);
    Q(t, 0) = w / r; Q(t, 1) = x / r; Q(t, 2) = y / r; Q(t, 3) = z / r;
    for (int i = 0; i < 3; ++i) B(t, i) = b[i];
  }
  return List::create(Named("q") = Q, Named("bias") = B);
}

// Extended Kalman filter (IMU) -----------------------------------------------
// The quaternion is the state, the gyroscope drives the prediction and the
// normalized accelerometer is the measurement. The small matrix products and
// the 3x3 inverse are written out by hand.

// [[Rcpp::export(rng = false)]]
NumericMatrix ekf_imu_cpp(const NumericMatrix& gyr, const NumericMatrix& acc, const NumericVector& q0,
                          double var_gyr, double var_acc, const NumericMatrix& P0,
                          const NumericVector& a_ref, double dt) {
  const int n = gyr.nrow();
  NumericMatrix Q(n, 4);
  for (int i = 0; i < 4; ++i) Q(0, i) = q0[i];
  double P[4][4], F[4][4], FP[4][4], Pt[4][4], W[4][3], H[3][4], HP[3][4], PHt[4][3], S[3][3], Si[3][3], K[4][3];
  double q[4], qt[4], v[3];
  for (int i = 0; i < 4; ++i)
    for (int j = 0; j < 4; ++j) P[i][j] = P0(i, j);
  const double r0 = a_ref[0], r1 = a_ref[1], r2 = a_ref[2];
  const double c = 0.5 * dt;

  for (int t = 1; t < n; ++t) {
    for (int i = 0; i < 4; ++i) q[i] = Q(t - 1, i);
    double ax = acc(t, 0), ay = acc(t, 1), az = acc(t, 2);
    const double a_norm = std::sqrt(ax * ax + ay * ay + az * az);
    if (a_norm == 0.0) {
      for (int i = 0; i < 4; ++i) Q(t, i) = q[i];
      continue;
    }
    ax /= a_norm; ay /= a_norm; az /= a_norm;

    // Prediction: F = I + (dt/2) Omega(gyr), q_t = F q
    const double hx = c * gyr(t, 0), hy = c * gyr(t, 1), hz = c * gyr(t, 2);
    F[0][0] = 1.0; F[0][1] = -hx;  F[0][2] = -hy;  F[0][3] = -hz;
    F[1][0] = hx;  F[1][1] = 1.0;  F[1][2] = hz;   F[1][3] = -hy;
    F[2][0] = hy;  F[2][1] = -hz;  F[2][2] = 1.0;  F[2][3] = hx;
    F[3][0] = hz;  F[3][1] = hy;   F[3][2] = -hx;  F[3][3] = 1.0;
    for (int i = 0; i < 4; ++i) qt[i] = F[i][0] * q[0] + F[i][1] * q[1] + F[i][2] * q[2] + F[i][3] * q[3];

    // Process noise var_gyr * W W^T, with W = df/dgyr; P_t = F P F^T + var_gyr W W^T
    W[0][0] = -c * q[1]; W[0][1] = -c * q[2]; W[0][2] = -c * q[3];
    W[1][0] = c * q[0];  W[1][1] = -c * q[3]; W[1][2] = c * q[2];
    W[2][0] = c * q[3];  W[2][1] = c * q[0];  W[2][2] = -c * q[1];
    W[3][0] = -c * q[2]; W[3][1] = c * q[1];  W[3][2] = c * q[0];
    for (int i = 0; i < 4; ++i)
      for (int j = 0; j < 4; ++j) {
        double s = 0.0;
        for (int k = 0; k < 4; ++k) s += F[i][k] * P[k][j];
        FP[i][j] = s;
      }
    for (int i = 0; i < 4; ++i)
      for (int j = 0; j < 4; ++j) {
        double s = 0.0;
        for (int k = 0; k < 4; ++k) s += FP[i][k] * F[j][k];
        Pt[i][j] = s + var_gyr * (W[i][0] * W[j][0] + W[i][1] * W[j][1] + W[i][2] * W[j][2]);
      }

    // Expected measurement h(q_t) = R(q_t)^T a_ref (q_t normalized) and innovation v
    const double nq = std::sqrt(qt[0] * qt[0] + qt[1] * qt[1] + qt[2] * qt[2] + qt[3] * qt[3]);
    double qw = qt[0] / nq, qx = qt[1] / nq, qy = qt[2] / nq, qz = qt[3] / nq;
    v[0] = ax - ((1.0 - 2.0 * (qy * qy + qz * qz)) * r0 + 2.0 * (qx * qy + qw * qz) * r1 + 2.0 * (qx * qz - qw * qy) * r2);
    v[1] = ay - (2.0 * (qx * qy - qw * qz) * r0 + (1.0 - 2.0 * (qx * qx + qz * qz)) * r1 + 2.0 * (qw * qx + qy * qz) * r2);
    v[2] = az - (2.0 * (qx * qz + qw * qy) * r0 + 2.0 * (qy * qz - qw * qx) * r1 + (1.0 - 2.0 * (qx * qx + qy * qy)) * r2);

    // Measurement Jacobian H = dh/dq at q_t (ahrs 0.4.0)
    qw = qt[0]; qx = qt[1]; qy = qt[2]; qz = qt[3];
    H[0][0] = 2.0 * (r0 * qw + r1 * qz - r2 * qy);  H[0][1] = 2.0 * (r0 * qx + r1 * qy + r2 * qz);
    H[0][2] = 2.0 * (-r0 * qy + r1 * qx - r2 * qw); H[0][3] = 2.0 * (-r0 * qz + r1 * qw + r2 * qx);
    H[1][0] = 2.0 * (-r0 * qz + r1 * qw + r2 * qx); H[1][1] = 2.0 * (r0 * qy - r1 * qx + r2 * qw);
    H[1][2] = 2.0 * (r0 * qx + r1 * qy + r2 * qz);  H[1][3] = 2.0 * (-r0 * qw - r1 * qz + r2 * qy);
    H[2][0] = 2.0 * (r0 * qy - r1 * qx + r2 * qw);  H[2][1] = 2.0 * (r0 * qz - r1 * qw - r2 * qx);
    H[2][2] = 2.0 * (r0 * qw + r1 * qz - r2 * qy);  H[2][3] = 2.0 * (r0 * qx + r1 * qy + r2 * qz);

    // S = H P_t H^T + var_acc I, with HP = H P_t
    for (int i = 0; i < 3; ++i)
      for (int j = 0; j < 4; ++j)
        HP[i][j] = H[i][0] * Pt[0][j] + H[i][1] * Pt[1][j] + H[i][2] * Pt[2][j] + H[i][3] * Pt[3][j];
    for (int i = 0; i < 3; ++i) {
      for (int j = 0; j < 3; ++j)
        S[i][j] = HP[i][0] * H[j][0] + HP[i][1] * H[j][1] + HP[i][2] * H[j][2] + HP[i][3] * H[j][3];
      S[i][i] += var_acc;
    }

    // Closed-form 3x3 inverse (adjugate / determinant)
    const double a = S[0][0], b = S[0][1], cc = S[0][2], d = S[1][0], e = S[1][1], f = S[1][2],
                 g = S[2][0], h = S[2][1], k = S[2][2];
    const double A_ = e * k - f * h, B_ = -(d * k - f * g), C_ = d * h - e * g;
    const double det = a * A_ + b * B_ + cc * C_;
    Si[0][0] = A_ / det; Si[0][1] = -(b * k - cc * h) / det; Si[0][2] = (b * f - cc * e) / det;
    Si[1][0] = B_ / det; Si[1][1] = (a * k - cc * g) / det;  Si[1][2] = -(a * f - cc * d) / det;
    Si[2][0] = C_ / det; Si[2][1] = -(a * h - b * g) / det;  Si[2][2] = (a * e - b * d) / det;

    // Kalman gain K = P_t H^T S^-1. P_t is only symmetric up to rounding,
    // so P_t H^T must not be replaced by (H P_t)^T: with a small var_acc,
    // that shortcut amplifies the rounding asymmetry until the filter
    // diverges (after about 8000 samples at var_acc = 2e-3).
    for (int i = 0; i < 4; ++i)
      for (int j = 0; j < 3; ++j)
        PHt[i][j] = Pt[i][0] * H[j][0] + Pt[i][1] * H[j][1] + Pt[i][2] * H[j][2] + Pt[i][3] * H[j][3];
    for (int i = 0; i < 4; ++i)
      for (int j = 0; j < 3; ++j) K[i][j] = PHt[i][0] * Si[0][j] + PHt[i][1] * Si[1][j] + PHt[i][2] * Si[2][j];

    // Correction: P = (I - K H) P_t, q = q_t + K v
    for (int i = 0; i < 4; ++i)
      for (int j = 0; j < 4; ++j) P[i][j] = Pt[i][j] - (K[i][0] * HP[0][j] + K[i][1] * HP[1][j] + K[i][2] * HP[2][j]);
    double qn[4];
    for (int i = 0; i < 4; ++i) qn[i] = qt[i] + K[i][0] * v[0] + K[i][1] * v[1] + K[i][2] * v[2];
    const double nr = std::sqrt(qn[0] * qn[0] + qn[1] * qn[1] + qn[2] * qn[2] + qn[3] * qn[3]);
    for (int i = 0; i < 4; ++i) Q(t, i) = qn[i] / nr;
  }
  return Q;
}
