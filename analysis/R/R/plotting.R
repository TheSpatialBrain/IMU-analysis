# Plots of IMU signals and of the outputs of AHRS filters ----

# Patterns matched against column names with separators (_ . - space) removed,
# in lower case. The captured group is the axis.
imu_column_patterns <- list(
  acc = c("^(?:a|acc|accel)([xyz])$"),
  gyr = c("^(?:g|gyr|gyro|w|omega)([xyz])$"),
  acc_g = c("^(?:a|acc)g([xyz])$", "^(?:a|acc)([xyz])g$"),
  acc_ng = c("^(?:a|acc)(?:ng|r)([xyz])$", "^(?:a|acc)([xyz])(?:ng|r)$"),
  quat = c("^q?([wxyz])$")
)
imu_column_axes <- list(acc = c("x", "y", "z"), gyr = c("x", "y", "z"), acc_g = c("x", "y", "z"),
                        acc_ng = c("x", "y", "z"), quat = c("w", "x", "y", "z"))

#' Find the Columns of IMU Signals and AHRS Outputs
#'
#' Finds the columns of acceleration, angular velocity, gravitational and
#' non-gravitational acceleration, and quaternions from their names. Names are
#' compared without separators (\code{_}, \code{.}, \code{-}, spaces) and
#' without regard to case. Recognized names, for each axis (\code{x} shown):
#' \itemize{
#'   \item acceleration (\code{acc}): \code{ax}, \code{acc_x}, \code{accX}, \code{accel_x};
#'   \item angular velocity (\code{gyr}): \code{gx}, \code{gyr_x}, \code{gyro_x},
#'         \code{wx}, \code{omega_x};
#'   \item gravitational acceleration (\code{acc_g}): \code{AGx}, \code{A_G_x},
#'         \code{A_Gx}, \code{acc_g_x}, \code{ax_G};
#'   \item non-gravitational acceleration (\code{acc_ng}): \code{AnGx},
#'         \code{A_nG_x}, \code{a_nGx}, \code{ax_nG}, \code{ax_R};
#'   \item quaternions (\code{quat}): \code{qw}, \code{qx}, \code{qy}, \code{qz}
#'         or \code{w}, \code{x}, \code{y}, \code{z}.
#' }
#' Same rules as \code{find_imu_columns()} in the Python package
#' \code{imu_analysis}.
#'
#' @param columns Character vector of column names, e.g. \code{colnames(data)}.
#'
#' @return A named list with elements \code{acc}, \code{gyr}, \code{acc_g},
#'   \code{acc_ng} and \code{quat}: the column names in axis order (x, y, z;
#'   or w, x, y, z for quaternions), or \code{NULL} if any axis is missing.
#'   An error is raised if several columns match the same axis of a group.
#'
#' @examples
#' find_imu_columns(c("time", "ax", "ay", "az", "gx", "gy", "gz", "AGx", "AGy", "AGz"))
#'
#' @export
find_imu_columns <- function(columns) {
  keys <- tolower(gsub("[[:space:]_.-]", "", columns))
  result <- list()
  for (group in names(imu_column_patterns)) {
    found <- list()
    for (k in seq_along(keys)) {
      for (pattern in imu_column_patterns[[group]]) {
        m <- regmatches(keys[k], regexec(pattern, keys[k], perl = TRUE))[[1]]
        if (length(m) == 2) {
          found[[m[2]]] <- c(found[[m[2]]], columns[k])
          break
        }
      }
    }
    ambiguous <- Filter(function(v) length(v) > 1, found)
    if (length(ambiguous) > 0) {
      stop(sprintf("Several columns match the same axis (%s): %s.", group,
                   paste(vapply(names(ambiguous), function(a) paste0(a, ": ", paste(ambiguous[[a]], collapse = ", ")),
                                character(1)), collapse = "; ")), call. = FALSE)
    }
    axes <- imu_column_axes[[group]]
    result[group] <- list(if (all(axes %in% names(found))) unname(unlist(found[axes])) else NULL)
  }
  result
}

#' Mix a Color With White
#'
#' @param color A color, as accepted by \code{grDevices::col2rgb()}.
#' @param amount Between 0 (unchanged) and 1 (white).
#'
#' @return A hexadecimal color string.
#'
#' @keywords internal
lighten_color <- function(color, amount) {
  rgb <- grDevices::col2rgb(color)[, 1] / 255
  rgb <- rgb + (1 - rgb) * amount
  grDevices::rgb(rgb[1], rgb[2], rgb[3])
}

#' Plot IMU Signals and AHRS Outputs (Interactive dygraphs)
#'
#' Plots IMU signals (e.g. the output of \code{load_imu()}), and the outputs of an AHRS filter when present, as
#' synchronized interactive \pkg{dygraphs} panels. The columns are found from
#' their names with \code{find_imu_columns()}. The data must have 3-axis
#' acceleration and angular velocity columns. Then:
#' \itemize{
#'   \item \strong{Without gravity information}, two panels: the acceleration
#'         (3 axes overlaid), then the angular velocity.
#'   \item \strong{With gravity information} (gravitational acceleration
#'         columns, or quaternions, from which it is computed with
#'         \code{gravity_in_sensor_frame()}), three panels: the gravitational
#'         acceleration, with the raw acceleration in lighter colors; the
#'         non-gravitational acceleration (its columns, or raw minus
#'         gravitational acceleration); the angular velocity.
#' }
#' When the data has both gravitational acceleration columns and quaternions
#' (as \code{load_imu(apply_filter = TRUE)} returns), the gravitational and
#' non-gravitational acceleration columns are plotted and the quaternions are
#' not used.
#'
#' Quaternions are assumed to follow the conventions of this package (order
#' given by their names, rotation from the sensor to the Earth frame, gravity
#' reference \code{(0, 0, 1)} as with \code{frame = "NED"}). Same behavior as
#' \code{plot_imu()} in the Python package \code{imu_analysis}.
#'
#' @param data IMU signals, possibly with AHRS outputs: a data frame, matrix or
#'   multivariate time series (\code{ts}, e.g. from \code{load_imu()}) with
#'   named columns.
#' @param sr Sampling rate (Hz), used for the time axis when \code{data} is
#'   neither a time series nor has a \code{time} column. Without either,
#'   samples are numbered from 0.
#' @param tlim Optional time range to plot, \code{c(start, end)}, in the units
#'   of the time axis. Long recordings are slow to display: plotting a few
#'   minutes at a time keeps the viewer responsive.
#' @param title Optional title.
#' @param xcol,ycol,zcol Colors of the x, y and z axes.
#' @param lighten How much lighter (mixed with white, between 0 and 1) the raw
#'   acceleration is drawn under the gravitational acceleration.
#'
#' In interactive sessions (e.g. RStudio), the panels are sized from the
#' current graphics device (\code{grDevices::dev.size("px")}), to fill the
#' viewer; otherwise they have fixed heights. The stylesheet
#' \code{inst/css/legend.css} places the legends.
#'
#' @return A browsable \code{htmltools::tagList} with the 2 or 3
#'   \pkg{dygraphs} widgets, synchronized (\code{group = "imudata"}), the last
#'   one with a range selector.
#'
#' @seealso \code{\link{load_imu}}, \code{\link{find_imu_columns}},
#'   \code{\link{gravity_in_sensor_frame}}
#'
#' @examples
#' \dontrun{
#' imu <- read.csv("~/Git/IMU-analysis/data/example_imu.csv")
#' plot_imu_dg(imu, sr = 300, tlim = c(85, 95))
#'
#' q <- ekf(as.matrix(imu[, c("gx", "gy", "gz")]) * pi / 180,
#'          as.matrix(imu[, c("ax", "ay", "az")]), frequency = 300,
#'          var_acc = 2e-3, var_gyr = 0.75)
#' plot_imu_dg(cbind(imu, q), sr = 300, tlim = c(85, 95))  # with gravity
#' }
#'
#' @export
plot_imu_dg <- function(data, sr = NULL, tlim = NULL, title = NULL,
                             xcol = "#ff7f0e", ycol = "#2ca02c", zcol = "#1f77b4",
                             lighten = 0.6) {
  if (!is.numeric(lighten) || length(lighten) != 1 || lighten < 0 || lighten > 1) {
    stop("`lighten` must be between 0 and 1.", call. = FALSE)
  }
  cols <- find_imu_columns(colnames(data))
  if (is.null(cols$acc) || is.null(cols$gyr)) {
    stop("`data` must have 3-axis acceleration (e.g. ax, ay, az) and angular velocity (e.g. gx, gy, gz) columns.",
         call. = FALSE)
  }
  colors <- c(xcol, ycol, zcol)
  get <- function(names) unname(as.matrix(data[, names, drop = FALSE]))

  # Time axis
  time_col <- colnames(data)[tolower(gsub("[[:space:]_.-]", "", colnames(data))) == "time"]
  if (stats::is.ts(data)) {
    t <- as.numeric(stats::time(data)); xlabel <- "Time (s)"
  } else if (length(time_col) > 0) {
    t <- as.numeric(data[, time_col[1]]); xlabel <- "Time (s)"
  } else if (!is.null(sr)) {
    t <- (seq_len(nrow(data)) - 1) / sr; xlabel <- "Time (s)"
  } else {
    t <- seq_len(nrow(data)) - 1; xlabel <- "Sample"
  }
  # (tolerance: the times of a ts are computed, so 0.5 s can be 0.4999999 s)
  tol <- 1e-9 * max(1, abs(c(0, tlim)))
  keep <- if (is.null(tlim)) rep(TRUE, length(t)) else t >= tlim[1] - tol & t <= tlim[2] + tol
  if (!any(keep)) stop("No sample in `tlim`.", call. = FALSE)
  t <- t[keep]

  acc <- get(cols$acc)[keep, , drop = FALSE]
  gyr <- get(cols$gyr)[keep, , drop = FALSE]

  # Gravitational and non-gravitational acceleration, if available
  acc_g <- NULL
  if (!is.null(cols$acc_g)) {
    acc_g <- get(cols$acc_g)[keep, , drop = FALSE]
  } else if (!is.null(cols$quat)) {
    acc_g <- unname(gravity_in_sensor_frame(get(cols$quat)[keep, , drop = FALSE]))
  }
  acc_ng <- NULL
  if (!is.null(acc_g)) {
    acc_ng <- if (!is.null(cols$acc_ng)) get(cols$acc_ng)[keep, , drop = FALSE] else acc - acc_g
  }

  lim <- function(...) {
    m <- 1.05 * max(abs(unlist(list(...))), na.rm = TRUE)
    if (m > 0) c(-m, m) else c(-1, 1)
  }
  # Panel sizes: fill the viewer in interactive sessions (like RStudio's),
  # fixed heights otherwise (dev.size() would open a graphics device)
  n_panels <- if (is.null(acc_g)) 2 else 3
  width <- NULL
  heights <- c(220, 260)  # other panels, last panel (with range selector)
  if (interactive()) {
    size <- grDevices::dev.size("px")
    width <- size[1] - 15
    heights <- pmax(150, c(size[2] / n_panels - 30, size[2] / n_panels + 10))
  }
  cssfile <- system.file("css", "legend.css", package = "imuAnalysis")
  if (!nzchar(cssfile) && file.exists(file.path("inst", "css", "legend.css"))) {
    cssfile <- file.path("inst", "css", "legend.css")
  }

  panel <- function(values, names, y_label, colors, y_range, last = FALSE, main = NULL) {
    df <- data.frame(time = t, values)
    colnames(df) <- c("time", names)
    g <- dygraphs::dygraph(df, group = "imudata", main = main, width = width,
                           height = if (last) heights[2] else heights[1]) |>
      dygraphs::dyOptions(strokeWidth = 1, colors = colors, drawXAxis = last) |>
      dygraphs::dyAxis("x", drawGrid = FALSE, label = if (last) xlabel else NULL) |>
      dygraphs::dyAxis("y", drawGrid = TRUE, valueRange = y_range, label = y_label) |>
      dygraphs::dyLegend(width = 400)
    if (nzchar(cssfile)) g <- dygraphs::dyCSS(g, css = cssfile)
    if (last) g <- dygraphs::dyRangeSelector(g, height = 25)
    g
  }

  axes <- c("x", "y", "z")
  graphs <- list()
  if (is.null(acc_g)) {
    graphs[[1]] <- panel(acc, axes, "Acceleration (g)", colors, lim(acc), main = title)
  } else {
    light <- vapply(colors, lighten_color, character(1), amount = lighten, USE.NAMES = FALSE)
    graphs[[1]] <- panel(cbind(acc, acc_g), c(paste(axes, "(raw)"), paste(axes, "(gravitational)")),
                         "Gravitational acc. (g)", c(light, colors), lim(acc, acc_g), main = title)
    graphs[[2]] <- panel(acc_ng, axes, "Non-grav. acc. (g)", colors, lim(acc_ng))
  }
  graphs[[length(graphs) + 1]] <- panel(gyr, axes, "Angular velocity (deg/s)", colors, lim(gyr), last = TRUE)

  htmltools::browsable(do.call(htmltools::tagList, graphs))
}
