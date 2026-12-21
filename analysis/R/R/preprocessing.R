# Preprocessing of IMU signals before attitude estimation ----

#' Interpolate Saturated Samples
#'
#' Replaces saturated samples by cubic-spline interpolation, column by column.
#' A sensor channel saturates when the measured quantity exceeds its
#' full-scale range (e.g. a gyroscope set to +/-1000 deg/s during a fast head
#' movement): the readings then stay at the limit of the range. This function
#' treats the samples whose absolute value is above \code{threshold} as missing
#' and replaces them by a natural cubic spline through the other samples of
#' the same column. The other samples are left unchanged. The samples are
#' assumed to be equally spaced in time. Same results as
#' \code{interpolate_saturated()} in the Python package \code{imu_analysis}.
#'
#' @param X A numeric vector, matrix or data frame of signals, one column per
#'   channel (e.g. gx, gy, gz).
#' @param threshold Positive number: samples with an absolute value strictly
#'   above \code{threshold} are replaced. Set it just below the full-scale
#'   range of the sensor, in the units of \code{X} (e.g. 999 for a gyroscope
#'   set to +/-1000 deg/s).
#'
#' @return A copy of \code{X}, of the same type and dimensions (with the same
#'   names), with the saturated samples interpolated.
#'
#' @examples
#' t <- 0:999
#' gyr <- pmin(pmax(1200 * sin(2 * pi * t / 200), -1000), 1000)  # clipped at +/-1000
#' gyr_fixed <- interpolate_saturated(gyr, threshold = 999)
#' range(gyr_fixed)
#'
#' @export
interpolate_saturated <- function(X, threshold) {
  if (!is.numeric(threshold) || length(threshold) != 1 || !is.finite(threshold) || threshold <= 0) {
    stop("`threshold` must be a positive number.", call. = FALSE)
  }
  is_df <- is.data.frame(X)
  is_vec <- is.null(dim(X)) && !is_df
  values <- if (is_vec) matrix(as.numeric(X), ncol = 1) else as.matrix(X)
  storage.mode(values) <- "double"
  if (nrow(values) == 0) stop("`X` must contain at least one sample.", call. = FALSE)
  if (any(!is.finite(values))) stop("`X` must not contain NA, NaN or infinite values.", call. = FALSE)

  t <- seq_len(nrow(values)) - 1
  for (j in seq_len(ncol(values))) {
    x <- values[, j]
    saturated <- abs(x) > threshold
    if (!any(saturated)) next
    if (saturated[1] || saturated[length(x)]) {
      stop(sprintf("Column %d: the first and last samples must not be saturated (no extrapolation).", j),
           call. = FALSE)
    }
    if (sum(!saturated) < 2) {
      stop(sprintf("Column %d: at least two samples must be unsaturated.", j), call. = FALSE)
    }
    spline <- stats::splinefun(t[!saturated], x[!saturated], method = "natural")
    values[saturated, j] <- spline(t[saturated])
  }

  if (is_vec) {
    out <- values[, 1]
    names(out) <- names(X)
    return(out)
  }
  if (is_df) {
    X[] <- as.data.frame(values)
    return(X)
  }
  values
}

#' Subtract Offsets From Accelerometer and Gyroscope Signals
#'
#' Corrects the accelerometer and gyroscope with the offsets (and stretch
#' factors) returned by \code{compute_offsets()}: the corrected signals are
#' \code{gyr - offset_gyr} and \code{stretch * (acc - offset_acc)}, per axis
#' (no stretch if \code{offsets} has no stretch columns), as in the
#' calibration model of \code{fit_acc_calibration()}. Same results as
#' \code{subtract_offsets()} in the Python package \code{imu_analysis}.
#'
#' The offsets are computed in the sensor's own axes (\code{compute_offsets()}
#' loads the data with \code{remap = FALSE}): apply them before any change of
#' axes, e.g. with \code{load_imu(..., offsets = offsets)}, which does so before
#' aligning the axes to the head reference frame.
#'
#' @param data IMU signals: a data frame, matrix or multivariate time series
#'   (\code{ts}, as returned by \code{load_imu(..., remap = FALSE)}) with
#'   named columns. Other columns (temperature, ...) are kept unchanged.
#' @param offsets Output of \code{compute_offsets()}: a matrix (or data frame)
#'   with rows \code{acc} and \code{gyr} and columns \code{offset.x},
#'   \code{offset.y}, \code{offset.z} and, optionally, \code{stretch.x},
#'   \code{stretch.y}, \code{stretch.z} (used for the accelerometer only).
#' @param col_acc,col_gyr Character vectors: names of the three accelerometer
#'   and gyroscope columns of \code{data}.
#'
#' @return A corrected copy of \code{data}, of the same class (data frame,
#'   matrix or \code{ts}) and with the same columns.
#'
#' @examples
#' data <- data.frame(ax = c(0.1, 0.5), ay = c(0, 0.2), az = c(1, 0.9),
#'                    gx = c(1, 2), gy = c(0, -1), gz = c(10, 10))
#' offsets <- rbind(acc = c(offset.x = 0.1, offset.y = -0.2, offset.z = 0.05),
#'                  gyr = c(offset.x = 1, offset.y = 2, offset.z = 3))
#' subtract_offsets(data, offsets)
#'
#' @export
subtract_offsets <- function(data, offsets, col_acc = c("ax", "ay", "az"), col_gyr = c("gx", "gy", "gz")) {
  o_cols <- c("offset.x", "offset.y", "offset.z")
  s_cols <- c("stretch.x", "stretch.y", "stretch.z")
  offsets <- as.matrix(offsets)
  if (!all(c("acc", "gyr") %in% rownames(offsets)) || !all(o_cols %in% colnames(offsets))) {
    stop("`offsets` must have rows 'acc' and 'gyr' and columns offset.x, offset.y, offset.z.", call. = FALSE)
  }
  missing_cols <- setdiff(c(col_acc, col_gyr), colnames(data))
  if (length(missing_cols) > 0) {
    stop(sprintf("`data` has no column(s) %s.", paste(missing_cols, collapse = ", ")), call. = FALSE)
  }
  o_acc <- as.numeric(offsets["acc", o_cols])
  o_gyr <- as.numeric(offsets["gyr", o_cols])
  stretch <- NULL
  if (any(s_cols %in% colnames(offsets))) {
    if (!all(s_cols %in% colnames(offsets))) {
      stop("`offsets` must have all three stretch columns, or none.", call. = FALSE)
    }
    stretch <- as.numeric(offsets["acc", s_cols])
  }
  if (any(!is.finite(o_acc))) stop("The accelerometer offsets must be finite numbers.", call. = FALSE)
  if (any(!is.finite(o_gyr))) stop("The gyroscope offsets must be finite numbers.", call. = FALSE)
  if (!is.null(stretch) && any(!is.finite(stretch))) stop("The stretch factors must be finite numbers.", call. = FALSE)

  acc <- sweep(as.matrix(data[, col_acc]), 2, o_acc)
  if (!is.null(stretch)) acc <- sweep(acc, 2, stretch, "*")
  gyr <- sweep(as.matrix(data[, col_gyr]), 2, o_gyr)

  out <- data
  out[, col_acc] <- acc
  out[, col_gyr] <- gyr
  out
}
