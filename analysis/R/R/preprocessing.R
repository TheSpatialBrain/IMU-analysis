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
