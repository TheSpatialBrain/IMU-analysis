# Attitude estimation filters (Madgwick, Mahony, EKF) ----
#
# R interface to the C++ ports (src/ahrs.cpp) of the IMU versions of three
# attitude estimators of the `ahrs` Python package, version 0.4.0
# (https://github.com/Mayitzin/ahrs), by Mario Garcia, MIT License (full notice
# in src/ahrs.cpp). Same equations, defaults and conventions as ahrs 0.4.0 and
# as the Python package imu_analysis (module imu_analysis.ahrs).

#' Initial Quaternion From One Accelerometer Sample
#'
#' Computes the orientation (roll and pitch, with yaw = 0) that aligns the
#' gravity reference with one accelerometer sample. Used as the default
#' initial orientation of \code{madgwick()}, \code{mahony()} and \code{ekf()}.
#' Same as \code{acc2q} in the Python package \code{ahrs}.
#'
#' @param acc Numeric vector of length 3. Accelerometer sample (any unit).
#'
#' @return Numeric vector of length 4: unit quaternion \code{(w, x, y, z)}.
#'   The identity \code{c(1, 0, 0, 0)} if \code{acc} has zero norm.
#'
#' @examples
#' acc2q(c(0, 0, 1))      # level: identity quaternion
#' acc2q(c(0.5, 0, 0.87))
#'
#' @seealso \code{madgwick()}, \code{mahony()}, \code{ekf()},
#'   \code{gravity_in_sensor_frame()}
#' @export
acc2q <- function(acc) {
  a <- as.numeric(acc)
  if (length(a) != 3 || any(!is.finite(a))) {
    stop("`acc` must be a finite numeric vector of length 3.", call. = FALSE)
  }
  a_norm <- sqrt(sum(a^2))
  if (a_norm == 0) return(c(w = 1, x = 0, y = 0, z = 0))
  a <- a / a_norm
  ex <- atan2(a[2], a[3])
  ey <- atan2(-a[1], sqrt(a[2]^2 + a[3]^2))
  q <- c(cos(ex / 2) * cos(ey / 2), sin(ex / 2) * cos(ey / 2),
         cos(ex / 2) * sin(ey / 2), -sin(ex / 2) * sin(ey / 2))
  stats::setNames(q / sqrt(sum(q^2)), c("w", "x", "y", "z"))
}

#' Check and Prepare the Inputs of the Attitude Filters
#'
#' Converts \code{gyr} and \code{acc} to numeric n x 3 matrices, checks them,
#' computes the time step and the initial quaternion.
#'
#' @param gyr,acc Matrices or data frames with 3 columns and the same number
#'   of rows.
#' @param frequency Positive numeric scalar (Hz).
#' @param q0 \code{NULL} or numeric vector of length 4.
#'
#' @return A list with \code{gyr}, \code{acc}, \code{dt} and \code{q0}.
#'
#' @keywords internal
ahrs_prepare <- function(gyr, acc, frequency, q0) {
  to_matrix <- function(x) {
    m <- as.matrix(x)
    storage.mode(m) <- "double"
    unname(m)
  }
  gyr <- to_matrix(gyr)
  acc <- to_matrix(acc)
  if (ncol(gyr) != 3 || !identical(dim(acc), dim(gyr))) {
    stop("`gyr` and `acc` must both have 3 columns and the same number of rows.", call. = FALSE)
  }
  if (nrow(gyr) == 0) stop("`gyr` and `acc` must contain at least one sample.", call. = FALSE)
  if (any(!is.finite(gyr)) || any(!is.finite(acc))) {
    stop("`gyr` and `acc` must not contain NA, NaN or infinite values.", call. = FALSE)
  }
  if (!is.numeric(frequency) || length(frequency) != 1 || !is.finite(frequency) || frequency <= 0) {
    stop("`frequency` must be a positive number (sampling rate in Hz).", call. = FALSE)
  }
  if (is.null(q0)) {
    q0 <- unname(acc2q(acc[1, ]))
  } else {
    q0 <- as.numeric(q0)
    if (length(q0) != 4 || any(!is.finite(q0)) || sum(q0^2) == 0) {
      stop("`q0` must be a nonzero numeric vector of length 4.", call. = FALSE)
    }
    q0 <- q0 / sqrt(sum(q0^2))
  }
  list(gyr = gyr, acc = acc, dt = 1 / frequency, q0 = q0)
}

#' Madgwick Orientation Filter (IMU)
#'
#' Madgwick's gradient-descent orientation filter for gyroscope and
#' accelerometer data. C++ port of \code{Madgwick} in the Python package
#' \code{ahrs} (version 0.4.0), with the same equations, default gain and
#' conventions.
#'
#' @param gyr Matrix or data frame with 3 columns: angular velocity in
#'   \strong{rad/s} (\code{load_imu()} returns deg/s: multiply by
#'   \code{pi / 180}).
#' @param acc Matrix or data frame with 3 columns and as many rows as
#'   \code{gyr}: acceleration (only its direction is used).
#' @param frequency Numeric. Sampling rate in Hz.
#' @param gain Numeric (default = 0.033). Filter gain (beta): weight of the
#'   accelerometer correction, as recommended for IMU data by Madgwick et al.
#'   (2011).
#' @param q0 Numeric vector of length 4 or \code{NULL} (default). Initial
#'   quaternion \code{(w, x, y, z)}; defaults to \code{acc2q(acc[1, ])}.
#'
#' @details
#' Row 1 of the result is the initial orientation; row \code{t} (t > 1)
#' updates row \code{t - 1} with gyroscope and accelerometer sample \code{t}
#' (the first gyroscope sample is not used). The reference frame is NED: a
#' level sensor at rest reads \code{acc} close to \code{(0, 0, 1)} g, as the
#' IMU data of this project.
#'
#' @return Numeric matrix with one row per sample and columns \code{w},
#'   \code{x}, \code{y}, \code{z} (unit quaternions).
#'
#' @references Madgwick, S. O. H., Harrison, A. J. L., Vaidyanathan, R.
#'   (2011). Estimation of IMU and MARG orientation using a gradient descent
#'   algorithm. IEEE International Conference on Rehabilitation Robotics.
#'
#' @examples
#' gyr <- matrix(0.01, nrow = 300, ncol = 3)              # rad/s
#' acc <- matrix(c(0, 0, 1), nrow = 300, ncol = 3, byrow = TRUE)
#' q <- madgwick(gyr, acc, frequency = 300)
#' head(gravity_in_sensor_frame(q))
#'
#' @seealso \code{mahony()}, \code{ekf()}, \code{gravity_in_sensor_frame()},
#'   \code{acc2q()}
#' @export
madgwick <- function(gyr, acc, frequency, gain = 0.033, q0 = NULL) {
  x <- ahrs_prepare(gyr, acc, frequency, q0)
  q <- madgwick_imu_cpp(x$gyr, x$acc, x$q0, as.numeric(gain), x$dt)
  colnames(q) <- c("w", "x", "y", "z")
  q
}

#' Mahony Orientation Filter With Gyroscope Bias Estimation (IMU)
#'
#' Mahony's nonlinear complementary filter for gyroscope and accelerometer
#' data. C++ port of \code{Mahony} in the Python package \code{ahrs} (version
#' 0.4.0), with the same equations, default gains and conventions.
#'
#' @inheritParams madgwick
#' @param k_P Numeric (default = 1). Proportional gain of the accelerometer
#'   correction.
#' @param k_I Numeric (default = 0.3). Integral gain (gyroscope bias
#'   estimation).
#' @param b0 Numeric vector of length 3 or \code{NULL} (default = zero).
#'   Initial gyroscope bias estimate in rad/s, for example the gyroscope
#'   offsets from \code{compute_offsets()} multiplied by \code{pi / 180}.
#' @param return_bias Logical (default = \code{FALSE}). If \code{TRUE}, also
#'   return the gyroscope bias estimate at each sample.
#'
#' @details
#' Output conventions as in \code{madgwick()}.
#'
#' The integral term accumulates the error between the measured and the
#' estimated gravity directions: \eqn{b \leftarrow b - k_I e \, dt}, with
#' \eqn{e = a \times v}. A constant gyroscope bias makes the estimate tilt
#' steadily, so \eqn{e} keeps its sign and \eqn{b} grows until it cancels the
#' bias; \eqn{b} is subtracted from the gyroscope readings. Because \eqn{e} is
#' always perpendicular to gravity, only the bias components that cause tilt
#' errors are corrected at any moment: the component about the vertical axis
#' is corrected only as the sensor tilts. \eqn{b} also absorbs sustained
#' linear accelerations, so it is an estimate, not a measurement, of the bias.
#'
#' @return If \code{return_bias = FALSE}, a numeric matrix with one row per
#'   sample and columns \code{w}, \code{x}, \code{y}, \code{z} (unit
#'   quaternions). If \code{return_bias = TRUE}, a list with elements
#'   \code{q} (that matrix) and \code{bias} (matrix with columns \code{x},
#'   \code{y}, \code{z}: bias estimate in rad/s after each sample; row 1 is
#'   \code{b0}).
#'
#' @references Mahony, R., Hamel, T., Pflimlin, J.-M. (2008). Nonlinear
#'   complementary filters on the special orthogonal group. IEEE Transactions
#'   on Automatic Control, 53(5), 1203-1218.
#'
#' @examples
#' # Level sensor at rest with a constant gyroscope bias (rad/s)
#' n <- 300 * 60
#' gyr <- matrix(c(0.02, -0.01, 0.005), nrow = n, ncol = 3, byrow = TRUE)
#' acc <- matrix(c(0, 0, 1), nrow = n, ncol = 3, byrow = TRUE)
#' res <- mahony(gyr, acc, frequency = 300, return_bias = TRUE)
#' tail(res$bias, 1)  # x and y biases learned; z not observable while level
#'
#' @seealso \code{madgwick()}, \code{ekf()}, \code{gravity_in_sensor_frame()}
#' @export
mahony <- function(gyr, acc, frequency, k_P = 1, k_I = 0.3, q0 = NULL, b0 = NULL,
                   return_bias = FALSE) {
  x <- ahrs_prepare(gyr, acc, frequency, q0)
  b0 <- if (is.null(b0)) c(0, 0, 0) else as.numeric(b0)
  if (length(b0) != 3 || any(!is.finite(b0))) {
    stop("`b0` must be a finite numeric vector of length 3.", call. = FALSE)
  }
  res <- mahony_imu_cpp(x$gyr, x$acc, x$q0, as.numeric(k_P), as.numeric(k_I), b0, x$dt)
  colnames(res$q) <- c("w", "x", "y", "z")
  colnames(res$bias) <- c("x", "y", "z")
  if (isTRUE(return_bias)) res else res$q
}

#' Extended Kalman Filter for Orientation (IMU)
#'
#' Extended Kalman filter for gyroscope and accelerometer data: the
#' quaternion is the state, the gyroscope drives the prediction and the
#' normalized accelerometer is the measurement. C++ port of \code{EKF} in the
#' Python package \code{ahrs} (version 0.4.0), with the same equations,
#' default noise variances and conventions (including the corrected
#' measurement Jacobian of version 0.4.0).
#'
#' @inheritParams madgwick
#' @param var_gyr Numeric (default = 0.09). Gyroscope noise variance (process
#'   noise).
#' @param var_acc Numeric (default = 0.25). Accelerometer noise variance
#'   (measurement noise).
#' @param P0 4 x 4 numeric matrix or \code{NULL} (default = identity). Initial
#'   state covariance.
#' @param frame Character: \code{"NED"} (default) or \code{"ENU"}. Sets the
#'   gravity reference to \code{(0, 0, 1)} (NED) or \code{(0, 0, -1)} (ENU), as
#'   in \code{ahrs} 0.4.0.
#'
#' @details Output conventions as in \code{madgwick()}.
#'
#' @return Numeric matrix with one row per sample and columns \code{w},
#'   \code{x}, \code{y}, \code{z} (unit quaternions).
#'
#' @references Sabatini, A. M. (2011). Kalman-filter-based orientation
#'   determination using inertial/magnetic sensors: observability analysis and
#'   performance evaluation. Sensors, 11(10), 9182-9206.
#'
#' @examples
#' gyr <- matrix(0.01, nrow = 300, ncol = 3)
#' acc <- matrix(c(0, 0, 1), nrow = 300, ncol = 3, byrow = TRUE)
#' q <- ekf(gyr, acc, frequency = 300)
#'
#' @seealso \code{madgwick()}, \code{mahony()}, \code{gravity_in_sensor_frame()}
#' @export
ekf <- function(gyr, acc, frequency, var_gyr = 0.3^2, var_acc = 0.5^2, P0 = NULL, q0 = NULL,
                frame = c("NED", "ENU")) {
  x <- ahrs_prepare(gyr, acc, frequency, q0)
  frame <- toupper(frame[1])
  if (!frame %in% c("NED", "ENU")) stop("`frame` must be \"NED\" or \"ENU\".", call. = FALSE)
  a_ref <- if (frame == "NED") c(0, 0, 1) else c(0, 0, -1)
  P0 <- if (is.null(P0)) diag(4) else as.matrix(P0)
  storage.mode(P0) <- "double"
  if (!identical(dim(P0), c(4L, 4L)) || any(!is.finite(P0))) {
    stop("`P0` must be a finite 4 x 4 matrix.", call. = FALSE)
  }
  for (nm in c("var_gyr", "var_acc")) {
    val <- get(nm)
    if (!is.numeric(val) || length(val) != 1 || !is.finite(val) || val <= 0) {
      stop("`", nm, "` must be a positive number.", call. = FALSE)
    }
  }
  q <- ekf_imu_cpp(x$gyr, x$acc, x$q0, var_gyr, var_acc, P0, a_ref, x$dt)
  colnames(q) <- c("w", "x", "y", "z")
  q
}

#' Gravity Direction in the Sensor Frame From Quaternions
#'
#' Computes \eqn{R(q)^\top (0, 0, 1)} for each quaternion: the unit vector that
#' a level sensor at rest would measure with its accelerometer (NED frame, as
#' in this project). Applied to the output of \code{madgwick()},
#' \code{mahony()} or \code{ekf()}, it gives the estimated tilt over time.
#'
#' @param q Numeric matrix with 4 columns \code{(w, x, y, z)} (one quaternion
#'   per row) or numeric vector of length 4. Normalized internally.
#'
#' @return Numeric matrix with columns \code{x}, \code{y}, \code{z} (one unit
#'   vector per row), or a named vector of length 3 if \code{q} is a vector.
#'
#' @examples
#' gravity_in_sensor_frame(acc2q(c(0.5, 0, 0.87)))  # close to the normalized sample
#'
#' @seealso \code{madgwick()}, \code{mahony()}, \code{ekf()}
#' @export
gravity_in_sensor_frame <- function(q) {
  single <- is.null(dim(q))
  Q <- if (single) matrix(as.numeric(q), nrow = 1) else as.matrix(q)
  storage.mode(Q) <- "double"
  if (ncol(Q) != 4) stop("`q` must have 4 columns (or be a vector of length 4).", call. = FALSE)
  Q <- Q / sqrt(rowSums(Q^2))
  w <- Q[, 1]; x <- Q[, 2]; y <- Q[, 3]; z <- Q[, 4]
  g <- cbind(x = 2 * (x * z - w * y), y = 2 * (w * x + y * z), z = 1 - 2 * (x * x + y * y))
  if (single) g[1, ] else g
}
