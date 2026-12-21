# Tests for the attitude estimation in load_imu() (apply_filter, filter_type).
#
# Same cases as the Python tests (analysis/python/tests/test_load_imu_filter.py).

fname_filter <- test_path("..", "..", "..", "..", "data", "calibration_data.txt")

load_quiet <- function(...) {
  out <- NULL
  utils::capture.output(out <- withCallingHandlers(
    load_imu(fname_filter, verbose = FALSE, ...),
    warning = function(w) if (grepl("^Gaps detected", conditionMessage(w))) invokeRestart("muffleWarning")
  ))
  out
}

test_that("load_imu adds no quaternions by default", {
  skip_if_not(file.exists(fname_filter), "calibration_data.txt not found")
  raw <- load_quiet()
  expect_false(any(c("qw", "qx", "qy", "qz") %in% colnames(raw)))
})

test_that("load_imu's filters give the same quaternions as running them", {
  skip_if_not(file.exists(fname_filter), "calibration_data.txt not found")
  raw <- load_quiet()
  gyr <- raw[, c("gx", "gy", "gz")] * pi / 180
  acc <- raw[, c("ax", "ay", "az")]
  expected <- list(
    ekf = ekf(gyr, acc, 300, frame = "NED", var_acc = 2e-3, var_gyr = 0.75),
    madgwick = madgwick(gyr, acc, 300, gain = 0.033),
    mahony = mahony(gyr, acc, 300, k_P = 1, k_I = 0.3)
  )
  for (ft in names(expected)) {
    d <- suppressWarnings(load_quiet(apply_filter = TRUE, filter_type = ft))
    expect_s3_class(d, "ts")
    expect_identical(colnames(d), c(colnames(raw), "qw", "qx", "qy", "qz"))
    expect_equal(d[, c("qw", "qx", "qy", "qz")], expected[[ft]], tolerance = 0, ignore_attr = TRUE)
    expect_length(plot_imu_dg(d, tlim = c(0, 10)), 3)  # directly usable by plot_imu_dg()
  }
})

test_that("load_imu warns without offsets, except with the Mahony filter", {
  skip_if_not(file.exists(fname_filter), "calibration_data.txt not found")
  expect_warning(load_quiet(apply_filter = TRUE, filter_type = "ekf"), "Attitude estimated without subtracting")
  expect_no_warning(load_quiet(apply_filter = TRUE, filter_type = "mahony"))
})

test_that("load_imu rejects an unknown filter", {
  skip_if_not(file.exists(fname_filter), "calibration_data.txt not found")
  expect_error(load_quiet(apply_filter = TRUE, filter_type = "kalman"), "should be one of")
})
