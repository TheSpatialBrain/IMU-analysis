#' @keywords internal
"_PACKAGE"

## usethis namespace: start
#' @useDynLib imuCalibration, .registration = TRUE
#' @importFrom Rcpp sourceCpp
## usethis namespace: end
NULL

#' Compute IMU Offsets from Immobility Periods
#'
#' This function estimates accelerometer and gyroscope offsets from an IMU
#' recording by detecting periods of immobility. The immobility threshold is
#' derived from the angular velocity distribution. For each detected immobility
#' period (with an optional safety margin), average sensor values are used to
#' compute offsets. Optionally, accelerometer stretch factors can be estimated.
#' A diagnostic PDF report with plots is saved alongside the IMU data file.
#'
#' @param fname Character string. Full path to the IMU data file to analyze.
#' @param zs Numeric (default = 5). Multiplier applied to the half-width at
#'   half-maximum of the angular velocity distribution to compute the immobility
#'   threshold.
#' @param excl Numeric (default = 5). Safety margin (in percent) to exclude data
#'   at the beginning and end of each detected immobility period.
#' @param stretch Logical (default = \code{FALSE}). If \code{TRUE}, compute both
#'   accelerometer offsets and axis-specific stretch factors. If \code{FALSE},
#'   compute offsets only.
#' @param verbose Logical (default = \code{TRUE}). If \code{TRUE}, print progress
#'   messages during computation.
#' @param dest Character string (optional, default = \code{NULL}). File path
#'   where the resulting offset matrix should be saved using
#'   \code{utils::write.table}.
#' @param xcol Character string. Line color for the X-axis acceleration trace in
#'   the diagnostic plot (default = \code{"#ff7f0e"}).
#' @param ycol Character string. Line color for the Y-axis acceleration trace in
#'   the diagnostic plot (default = \code{"#2ca02c"}).
#' @param zcol Character string. Line color for the Z-axis acceleration trace in
#'   the diagnostic plot (default = \code{"#1f77b4"}).
#' @param ... Additional arguments passed to \code{\link{load_imu}}. These can be
#'   used to override the accelerometer range (\code{ra}), gyroscope range
#'   (\code{rg}), or sampling frequency (\code{sf}).
#'
#' @details
#' The function first loads the IMU file without applying filters or axis
#' inversion. It then estimates the angular velocity distribution and defines an
#' immobility threshold based on \code{zs}. Contiguous time intervals below this
#' threshold are identified as immobility periods, from which a margin
#' (\code{excl}%) is excluded.
#'
#' Gyroscope offsets are computed as the mean values of the gyroscope channels
#' during immobility. Accelerometer offsets are estimated either via numerical
#' optimization of the bias vector (\code{stretch = FALSE}) or jointly with
#' axis-specific stretch factors (\code{stretch = TRUE}).
#'
#' If range values (\code{ra}, \code{rg}) or sampling frequency (\code{sf}) are
#' not provided through the ellipsis and the IMU file contains a header, they
#' are read from the header. If no header is available, default values in
#' \code{load_imu()} are used. Explicit values passed via \code{...} always
#' take precedence.
#'
#' A PDF file containing a histogram of angular velocities with the computed
#' threshold and time series plots of acceleration with immobility periods
#' highlighted is generated in the same directory as the IMU file. If a valid
#' file path is provided via \code{dest}, the output offset matrix is also
#' saved to disk.
#'
#' @return A numeric matrix with two rows:
#' \describe{
#'   \item{\code{"acc"}}{Estimated accelerometer offsets (and stretch factors if requested).}
#'   \item{\code{"gyr"}}{Estimated gyroscope offsets.}
#' }
#' Column names correspond to sensor axes (\code{x}, \code{y}, \code{z}). If
#' \code{stretch = TRUE}, additional columns for accelerometer stretch factors
#' are included.
#'
#' @note
#' This function requires the helper functions \code{load_imu()},
#' \code{findblocksCpp()}, \code{acc_offset_optim()}, and
#' \code{acc_offset_stretch_optim()} to be available in the environment.
#'
#' @examples
#' \dontrun{
#' imu_file <- "~/path/to/imu_data.txt"
#' out_file <- "~/path/to/offsets.txt"
#'
#' # Basic usage
#' offsets <- compute_offsets(imu_file, zs = 5, excl = 5, stretch = FALSE, dest = out_file)
#'
#' # Override ranges and compute with stretch
#' offsets <- compute_offsets(imu_file, ra = 4, rg = 500, stretch = TRUE)
#' }
#'
#' @export
compute_offsets <- function(fname,
                            zs = 5,
                            excl = 5,
                            stretch = FALSE,
                            verbose = TRUE,
                            dest = NULL,
                            xcol = "#ff7f0e",
                            ycol = "#2ca02c",
                            zcol = "#1f77b4",
                            ...) {
  
  data <- load_imu(fname, remap = FALSE, verbose = verbose, ...)
  a <- c("ax", "ay", "az")
  gyr <- c("gx", "gy", "gz")
  
  # Prepare layout for plots
  dest_pdf <- file.path(dirname(fname), sub("\\.txt$", ".pdf", basename(fname)))
  pdf(file = dest_pdf, width = 9, height = 3.5)
  on.exit(dev.off(), add = TRUE)
  par(oma = c(0, 0, 2, 0), mar = c(3, 3, 1, 1), mgp = c(1.6, 0.6, 0))
  layout(t(matrix(c(1, 2, 2, 2))))
  
  # Find optimal angular velocity threshold
  as <- sqrt(rowSums(data[, gyr]^2)) # Angular speed.
  das <- density(as[which(as < 20)], bw = 0.001)
  wmax <- which.max(das$y)
  lv <- length(das$x)
  m <- das$x[wmax]
  fw <- diff(c(
    suppressWarnings(
      approx(x = das$y[1:wmax], y = das$x[1:wmax], xout = max(das$y) / 2)$y
    ),
    suppressWarnings(
      approx(x = das$y[wmax:lv], y = das$x[wmax:lv], xout = max(das$y) / 2)$y
    )
  ))
  immth <- m + zs * fw
  
  # Plot angular speed histogram with computed immobility threshold
  plot(das$y ~ das$x, xlim = c(0, m + 10 * fw), t = "l",
       xlab = "Angular speed (deg/s)", ylab = "Density")
  abline(v = immth, col = 2, lwd = 2)
  
  # Find periods of immobility
  fb <- findblocksCpp(which(as < immth))$blocks # Find immobility periods
  gi <- which(sapply(fb, function(i) length(i) >= frequency(data)))
  if (length(gi) == 0) {
    if (verbose) message("Found no immobility periods in ", basename(fname), ".")
    return(invisible(NULL))
  }
  if (verbose) {
    cat("Found ", length(gi), " immobility period", ifelse(length(gi) > 1, "s", ""),
        " in ", basename(fname), ".\n", sep = "")
  }
  fb <- fb[gi]
  
  # Immobility periods with a safety margin on each side
  imm_periods <- t(sapply(fb, function(i) {
    rg <- range(i)
    edge <- 1e-2 * excl * diff(rg)
    c(ceiling(rg[1] + edge), floor(rg[2] - edge))
  }))
  
  # Plot immobility periods
  a_max <- 1.05 * max(abs(range(data[, a])))
  rg <- range(time(data))
  plot(window(data[, "ax"], rg[1], rg[2]), t = "l", col = xcol,
       ylim = c(-a_max, a_max), ylab = "Acceleration (g)", xlab = "Time (s)")
  lines(window(data[, "ay"], rg[1], rg[2]), t = "l", col = ycol)
  lines(window(data[, "az"], rg[1], rg[2]), t = "l", col = zcol)
  tvec <- time(data)
  for (i in seq_len(nrow(imm_periods))) {
    rg <- range(imm_periods[i, ])
    rect(tvec[rg[1]], -a_max, tvec[rg[2]], a_max, col = rgb(0, 0, 0, 0.1), border = NA)
  }
  mtext(basename(fname), 3, 0.75)
  
  # Gyroscope offsets
  gi_idx <- unlist(apply(imm_periods, 1, function(j) j[1]:j[2]))
  offsets_gyros <- apply(data[gi_idx, gyr, drop = FALSE], 2, mean)
  names(offsets_gyros) <- paste("offset", gyr, sep = ".")
  if (stretch) offsets_gyros <- c(offsets_gyros, rep(NA, 3))
  
  # Accelerometer offsets
  avals <- as.data.frame(t(sapply(seq_len(nrow(imm_periods)), function(j) {
    apply(data[imm_periods[j, 1]:imm_periods[j, 2], a, drop = FALSE], 2, mean)
  })))
  if (stretch) {
    offsets_acc <- optim(par = rep(c(0, 1), c(3, 3)), fn = acc_offset_stretch_optim, data = avals)$par
    names(offsets_acc) <- c(paste("offset", a, sep = "."), paste("stretch", a, sep = "."))
  } else {
    offsets_acc <- optim(par = rep(0, 3), fn = acc_offset_optim, data = avals)$par
    names(offsets_acc) <- paste("offset", a, sep = ".")
  }
  
  # Format and save output
  res <- matrix(unlist(list("acc" = offsets_acc, "gyr" = offsets_gyros)), nrow = 2, byrow = TRUE)
  colnames(res) <- gsub("a", "", names(offsets_acc))
  rownames(res) <- c("acc", "gyr")
  
  # Save offsets in file
  if (!is.null(dest) && is.character(dest)) {
    utils::write.table(res, file = dest)
  }
  
  return(res)
}

# Compute accelerometer offsets through optimization
acc_offset_optim <- function(data, par) {
  # Returns: sum(abs(norm_of_acceleration - 1))
  with(data, sum(abs(sqrt((ax-par[1])^2+(ay-par[2])^2+(az-par[3])^2)-1)))
}

# Compute accelerometer offsets through optimization with stretch
acc_offset_stretch_optim <- function(data, par) {
  # Returns: sum(abs(norm_of_acceleration - 1))
  with(data, sum(abs(sqrt((par[4]*(ax-par[1]))^2+
                            (par[5]*(ay-par[2]))^2+
                            (par[6]*(az-par[3]))^2)-1)))
}