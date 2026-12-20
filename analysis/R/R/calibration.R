#' Compute IMU Offsets from Immobility Periods
#'
#' This function estimates accelerometer and gyroscope offsets from an IMU
#' recording by detecting periods of immobility. The immobility threshold is
#' derived from the angular velocity distribution. For each detected immobility
#' period (with an optional safety margin), average sensor values are used to
#' compute offsets. Optionally, accelerometer stretch factors can be estimated.
#' If \code{plot = TRUE}, a diagnostic figure is drawn on the current graphics
#' device.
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
#' @param plot Logical (default = \code{TRUE}). If \code{TRUE}, draw the
#'   diagnostic figure on the current graphics device. Nothing is saved to disk.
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
#' during immobility. Accelerometer offsets (\code{stretch = FALSE}), or offsets
#' and axis-specific stretch factors (\code{stretch = TRUE}), are fitted by least
#' squares with \code{fit_acc_calibration()}: the sum of squared deviations of the
#' calibrated acceleration norm from 1 g is minimized across immobility periods.
#' The fit runs in two steps (offsets only, then offsets and stretch factors
#' starting from those offsets), stops with an error if there are too few
#' immobility periods or if the optimizer does not converge, and warns if an
#' axis never points close to straight up and straight down.
#'
#' If range values (\code{ra}, \code{rg}) or sampling frequency (\code{sf}) are
#' not provided through the ellipsis and the IMU file contains a header, they
#' are read from the header. If no header is available, default values in
#' \code{load_imu()} are used. Explicit values passed via \code{...} always
#' take precedence.
#'
#' If \code{plot = TRUE}, a figure showing the angular velocity density with the
#' computed threshold and the acceleration time series with immobility periods
#' shaded is drawn on the current graphics device (no file is written). If a
#' valid file path is provided via \code{dest}, the output offset matrix is
#' saved to disk.
#'
#' @return A numeric matrix with two rows:
#' \describe{
#'   \item{\code{"acc"}}{Estimated accelerometer offsets (and stretch factors if requested).}
#'   \item{\code{"gyr"}}{Estimated gyroscope offsets.}
#' }
#' Column names correspond to sensor axes (\code{x}, \code{y}, \code{z}). If
#' \code{stretch = TRUE}, additional columns for accelerometer stretch factors
#' are included. The full accelerometer fit (standard errors and per-hold
#' residuals) is attached as the \code{"acc_fit"} attribute.
#'
#' @note
#' This function requires the helper functions \code{load_imu()},
#' \code{find_blocks()}, and \code{fit_acc_calibration()} to be available in
#' the environment.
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
                            plot = TRUE,
                            xcol = "#ff7f0e",
                            ycol = "#2ca02c",
                            zcol = "#1f77b4",
                            ...) {
  
  data <- load_imu(fname, remap = FALSE, verbose = verbose, ...)
  a <- c("ax", "ay", "az")
  gyr <- c("gx", "gy", "gz")
  
  # Prepare layout for plots on the current graphics device
  if (plot) {
    op <- par(oma = c(0, 0, 2, 0), mar = c(3, 3, 1, 1), mgp = c(1.6, 0.6, 0))
    on.exit(par(op), add = TRUE)
    layout(t(matrix(c(1, 2, 2, 2))))
    on.exit(layout(1), add = TRUE)
  }
  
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
  if (plot) {
    graphics::plot(das$y ~ das$x, xlim = c(0, m + 10 * fw), t = "l",
                   xlab = "Angular speed (deg/s)", ylab = "Density")
    abline(v = immth, col = 2, lwd = 2)
  }
  
  # Find periods of immobility
  fb <- find_blocks(which(as < immth))$blocks # Find immobility periods
  gi <- which(vapply(fb, length, integer(1)) >= frequency(data))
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
  if (plot) {
    a_max <- 1.05 * max(abs(range(data[, a])))
    rg <- range(time(data))
    graphics::plot(window(data[, "ax"], rg[1], rg[2]), t = "l", col = xcol,
                   ylim = c(-a_max, a_max), ylab = "Acceleration (g)", xlab = "Time (s)")
    lines(window(data[, "ay"], rg[1], rg[2]), t = "l", col = ycol)
    lines(window(data[, "az"], rg[1], rg[2]), t = "l", col = zcol)
    tvec <- time(data)
    for (i in seq_len(nrow(imm_periods))) {
      rg <- range(imm_periods[i, ])
      rect(tvec[rg[1]], -a_max, tvec[rg[2]], a_max, col = rgb(0, 0, 0, 0.1), border = NA)
    }
    mtext(basename(fname), 3, 0.75)
  }
  
  # Gyroscope offsets
  gi_idx <- unlist(apply(imm_periods, 1, function(j) j[1]:j[2]))
  offsets_gyros <- apply(data[gi_idx, gyr, drop = FALSE], 2, mean)
  names(offsets_gyros) <- paste("offset", gyr, sep = ".")
  if (stretch) offsets_gyros <- c(offsets_gyros, rep(NA, 3))
  
  # Accelerometer offsets
  avals <- as.data.frame(t(sapply(seq_len(nrow(imm_periods)), function(j) {
    apply(data[imm_periods[j, 1]:imm_periods[j, 2], a, drop = FALSE], 2, mean)
  })))
  fit <- fit_acc_calibration(avals[, a], stretch = stretch)
  offsets_acc <- fit$params
  if (stretch) {
    names(offsets_acc) <- c(paste("offset", a, sep = "."), paste("stretch", a, sep = "."))
  } else {
    names(offsets_acc) <- paste("offset", a, sep = ".")
  }

  # Format and save output
  res <- matrix(unlist(list("acc" = offsets_acc, "gyr" = offsets_gyros)), nrow = 2, byrow = TRUE)
  colnames(res) <- gsub("a", "", names(offsets_acc))
  rownames(res) <- c("acc", "gyr")

  if (verbose) {
    cat(sprintf("Accelerometer fit on %d holds: |norm - 1| median %.4f g, max %.4f g.\n",
                fit$n_holds, fit$median_abs, fit$max_abs))
    cat("Standard errors: ",
        paste(sprintf("%s %.4f", colnames(res), fit$std_errors), collapse = ", "),
        "\n", sep = "")
  }

  # Save offsets in file
  if (!is.null(dest) && is.character(dest)) {
    utils::write.table(res, file = dest)
  }

  attr(res, "acc_fit") <- fit
  return(res)
}

# Accelerometer calibration fit ----

# Minimum number of immobility periods (holds) for each model: 3 parameters
# (offsets only) or 6 parameters (offsets + stretch), plus a margin.
MIN_HOLDS_OFFSET <- 4
MIN_HOLDS_STRETCH <- 9

#' Per-Hold Deviation of the Calibrated Acceleration Norm From 1 g
#'
#' Residuals minimized by \code{fit_acc_calibration()}:
#' \eqn{\lVert s \circ (a_i - o) \rVert - 1} for each hold \eqn{i}.
#'
#' @param par Numeric vector: offsets \code{(ox, oy, oz)}, optionally followed
#'   by stretch factors \code{(sx, sy, sz)} (stretch 1 if omitted).
#' @param A Numeric n x 3 matrix of mean accelerations (g), one row per hold.
#'
#' @return Numeric vector of length n.
#'
#' @keywords internal
acc_norm_residuals <- function(par, A) {
  s <- if (length(par) == 6) par[4:6] else c(1, 1, 1)
  scaled <- sweep(sweep(A, 2, par[1:3], "-"), 2, s, "*")
  sqrt(rowSums(scaled^2)) - 1
}

#' Analytical Jacobian of the Acceleration-Norm Residuals
#'
#' Derivatives of \code{acc_norm_residuals()} with respect to \code{par},
#' used for the BFGS gradient and the standard errors in
#' \code{fit_acc_calibration()}.
#'
#' @inheritParams acc_norm_residuals
#'
#' @return Numeric matrix with n rows and \code{length(par)} columns.
#'
#' @keywords internal
acc_norm_jacobian <- function(par, A) {
  s <- if (length(par) == 6) par[4:6] else c(1, 1, 1)
  diff <- sweep(A, 2, par[1:3], "-")
  scaled <- sweep(diff, 2, s, "*")
  norms <- sqrt(rowSums(scaled^2))
  d_offsets <- -sweep(scaled, 2, s, "*") / norms
  if (length(par) == 3) return(d_offsets)
  cbind(d_offsets, diff * scaled / norms)
}

#' Fit Accelerometer Offsets (and Stretch Factors) to Static Holds
#'
#' Least-squares fit of the accelerometer calibration model used by
#' \code{compute_offsets()}: minimizes
#' \eqn{\sum_i (\lVert s \circ (a_i - o) \rVert - 1)^2} over the offsets
#' \eqn{o} and, if \code{stretch = TRUE}, the stretch factors \eqn{s}. Uses
#' base R only (\code{optim(method = "BFGS")} with an analytical gradient).
#'
#' @param avals Numeric matrix or data frame with 3 columns: mean
#'   \code{(ax, ay, az)} in g for each hold (one row per hold).
#' @param stretch Logical. If \code{TRUE}, also fit one stretch factor per axis.
#' @param coverage_g Numeric (default = 0.8). Warn if an axis never reaches
#'   both \code{+coverage_g} and \code{-coverage_g} across holds.
#'
#' @details
#' The fit runs in two steps: offsets only (starting from zero), then, if
#' \code{stretch = TRUE}, offsets and stretch factors together, starting from
#' the step-1 offsets and unit stretch. At least 4 holds (offsets only) or 9
#' holds (with stretch) are required. Standard errors are approximated from the
#' Jacobian at the solution: \eqn{\hat\sigma^2 (J^\top J)^{-1}}, with
#' \eqn{\hat\sigma^2} the residual sum of squares divided by the degrees of
#' freedom.
#'
#' @return A list with \code{params} (offsets, then stretch factors if fitted),
#'   \code{std_errors}, \code{residuals} (per-hold norm deviation from 1 g),
#'   \code{rms}, \code{median_abs}, \code{max_abs}, and \code{n_holds}.
#'
#' @keywords internal
fit_acc_calibration <- function(avals, stretch = FALSE, coverage_g = 0.8) {
  A <- as.matrix(avals)
  storage.mode(A) <- "double"
  if (ncol(A) != 3) {
    stop("`avals` must have 3 columns: one row of mean (ax, ay, az) per hold.", call. = FALSE)
  }

  n_holds <- nrow(A)
  n_min <- if (stretch) MIN_HOLDS_STRETCH else MIN_HOLDS_OFFSET
  if (n_holds < n_min) {
    model <- if (stretch) "offsets and stretch factors" else "offsets"
    stop("Found ", n_holds, " immobility periods; at least ", n_min,
         " are needed to fit ", model, ".", call. = FALSE)
  }

  weak_axes <- c("x", "y", "z")[apply(A, 2, function(v) max(v) < coverage_g || min(v) > -coverage_g)]
  if (length(weak_axes) > 0) {
    warning("Accelerometer axis/axes ", paste(weak_axes, collapse = ", "),
            " never reach both +", coverage_g, " g and -", coverage_g,
            " g across holds; their offset and stretch estimates are less certain. ",
            "Consider adding holds in which these axes point straight up and straight down.",
            call. = FALSE)
  }

  fit_step <- function(par0, label) {
    o <- stats::optim(
      par = par0,
      fn = function(p) sum(acc_norm_residuals(p, A)^2),
      gr = function(p) 2 * drop(crossprod(acc_norm_jacobian(p, A), acc_norm_residuals(p, A))),
      method = "BFGS",
      control = list(maxit = 1000, reltol = 1e-14)
    )
    if (o$convergence != 0) {
      stop("Accelerometer ", label, " fit did not converge (optim code ", o$convergence, ").",
           call. = FALSE)
    }
    o$par
  }

  # Step 1: offsets only
  par <- fit_step(c(0, 0, 0), "offset")
  # Step 2: offsets and stretch factors, starting from the step-1 offsets
  if (stretch) par <- fit_step(c(par, 1, 1, 1), "offset and stretch")

  residuals <- acc_norm_residuals(par, A)
  J <- acc_norm_jacobian(par, A)
  dof <- n_holds - length(par)
  jtj <- crossprod(J)
  std_errors <- rep(NA_real_, length(par))
  if (dof > 0 && qr(jtj)$rank == length(par)) {
    std_errors <- sqrt(diag(sum(residuals^2) / dof * solve(jtj)))
  }

  list(
    params = par,
    std_errors = std_errors,
    residuals = residuals,
    rms = sqrt(mean(residuals^2)),
    median_abs = stats::median(abs(residuals)),
    max_abs = max(abs(residuals)),
    n_holds = n_holds
  )
}