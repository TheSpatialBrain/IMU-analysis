# Tests for the attitude filters (madgwick(), mahony(), ekf()).
#
# The reference tests compare with the shared reference outputs in
# fixtures/ahrs_reference_*.csv.gz: quaternions computed by the Python package
# ahrs 0.4.0 (and Mahony's bias history from the validated Python port), made
# by analysis/python/scripts/make_ahrs_reference.py. The Python package is
# tested against the same files (analysis/python/tests/test_ahrs_reference.py).

FREQ <- 300
B0 <- c(0.01, -0.02, 0.005)

CASES <- list(
  madgwick_default  = list(fn = madgwick, args = list()),
  madgwick_gain     = list(fn = madgwick, args = list(gain = 0.1)),
  mahony_default    = list(fn = mahony, args = list()),
  mahony_gains_bias = list(fn = mahony, args = list(k_P = 0.5, k_I = 0.1, b0 = B0)),
  ekf_default       = list(fn = ekf, args = list()),
  ekf_noises        = list(fn = ekf, args = list(var_gyr = 0.01, var_acc = 0.1)),
  ekf_enu           = list(fn = ekf, args = list(frame = "ENU"))
)

read_reference <- function(label) {
  utils::read.csv(test_path("fixtures", paste0("ahrs_reference_", label, ".csv.gz")))
}

cols <- function(ref, case, comps) as.matrix(ref[, paste0(case, ".", comps)])

for (label in c("simulated", "recorded")) {
  ref <- read_reference(label)
  gyr <- as.matrix(ref[, c("gx", "gy", "gz")])
  acc <- as.matrix(ref[, c("ax", "ay", "az")])

  for (case in names(CASES)) {
    test_that(paste("quaternions match the reference:", case, "/", label), {
      res <- do.call(CASES[[case]]$fn, c(list(gyr, acc, FREQ), CASES[[case]]$args))
      expect_equal(unname(res), unname(cols(ref, case, c("w", "x", "y", "z"))), tolerance = 1e-10)
    })
  }

  for (case in c("mahony_default", "mahony_gains_bias")) {
    test_that(paste("Mahony bias matches the reference:", case, "/", label), {
      res <- do.call(mahony, c(list(gyr, acc, FREQ, return_bias = TRUE), CASES[[case]]$args))
      expect_equal(unname(res$bias), unname(cols(ref, case, c("bias_x", "bias_y", "bias_z"))),
                   tolerance = 1e-12)
    })
  }

  test_that(paste("gravity direction matches the reference:", label), {
    q <- cols(ref, "madgwick_default", c("w", "x", "y", "z"))
    expect_equal(unname(gravity_in_sensor_frame(q)),
                 unname(cols(ref, "gravity_madgwick_default", c("x", "y", "z"))), tolerance = 1e-14)
  })
}

# Behaviour without reference files ----

make_motion <- function(n, seed) {
  set.seed(seed)
  list(gyr = matrix(stats::rnorm(3 * n, 0, 0.5), n, 3),
       acc = sweep(matrix(stats::rnorm(3 * n, 0, 0.01), n, 3), 2, c(0.1, -0.2, 1), "+"))
}

for (nm in c("madgwick", "mahony", "ekf")) {
  fn <- get(nm)

  test_that(paste(nm, "follows the output conventions"), {
    d <- make_motion(200, 2)
    q <- fn(d$gyr, d$acc, FREQ)
    expect_equal(dim(q), c(200L, 4L))
    expect_equal(colnames(q), c("w", "x", "y", "z"))
    expect_equal(unname(sqrt(rowSums(q^2))), rep(1, 200), tolerance = 1e-12)
    expect_equal(unname(q[1, ]), unname(acc2q(d$acc[1, ])))
    expect_equal(unname(fn(d$gyr, d$acc, FREQ, q0 = c(2, 0, 0, 0))[1, ]), c(1, 0, 0, 0))
    expect_equal(fn(as.data.frame(d$gyr), as.data.frame(d$acc), FREQ), q)
  })

  test_that(paste(nm, "converges to a static tilt from a wrong start"), {
    set.seed(3)
    true_up <- c(0.3, -0.5, 0.8) / sqrt(sum(c(0.3, -0.5, 0.8)^2))
    n <- 60 * FREQ
    acc <- sweep(matrix(stats::rnorm(3 * n, 0, 0.01), n, 3), 2, true_up, "+")
    gyr <- matrix(stats::rnorm(3 * n, 0, 1e-3), n, 3)
    q <- fn(gyr, acc, FREQ, q0 = c(1, 0, 0, 0))
    g_end <- gravity_in_sensor_frame(q[n, ])
    angle <- acos(min(1, max(-1, sum(g_end * true_up)))) * 180 / pi
    expect_lt(angle, 1)
  })
}

test_that("ekf stays stable with a small accelerometer noise", {
  # Regression test: computing the Kalman gain as (H P_t)^T instead of
  # P_t H^T made the filter diverge to NaN after about 8000 samples here.
  # Noise variances as used in DISSeCT (Fayat et al., 2021).
  set.seed(7)
  n <- 12000
  gyr <- matrix(stats::rnorm(3 * n, 0, 0.5), n, 3)
  acc <- sweep(matrix(stats::rnorm(3 * n, 0, 0.1), n, 3), 2, c(0, 0, 1), "+")
  q <- ekf(gyr, acc, FREQ, var_gyr = 0.75, var_acc = 2e-3)
  expect_true(all(is.finite(q)))
  expect_equal(unname(sqrt(rowSums(q^2))), rep(1, n), tolerance = 1e-12)
})

test_that("mahony(return_bias = TRUE) returns quaternions and bias history", {
  d <- make_motion(100, 5)
  b0 <- c(0.1, 0.2, 0.3)
  res <- mahony(d$gyr, d$acc, FREQ, b0 = b0, return_bias = TRUE)
  expect_named(res, c("q", "bias"))
  expect_equal(dim(res$bias), c(100L, 3L))
  expect_equal(unname(res$bias[1, ]), b0)
  expect_equal(res$q, mahony(d$gyr, d$acc, FREQ, b0 = b0))
})

test_that("mahony estimates a constant bias of the horizontal axes", {
  # Level sensor at rest with a constant gyroscope bias: x and y are learned,
  # z (rotation about the vertical) is not observable from gravity.
  set.seed(6)
  true_bias <- c(0.02, -0.01, 0.005)
  n <- 60 * FREQ
  gyr <- sweep(matrix(stats::rnorm(3 * n, 0, 1e-3), n, 3), 2, true_bias, "+")
  acc <- sweep(matrix(stats::rnorm(3 * n, 0, 0.005), n, 3), 2, c(0, 0, 1), "+")
  bias <- mahony(gyr, acc, FREQ, return_bias = TRUE)$bias
  expect_lt(max(abs(bias[n, 1:2] - true_bias[1:2])), 1e-3)  # absolute, in rad/s
  expect_lt(abs(bias[n, 3]), 1e-3)
})

test_that("acc2q and gravity_in_sensor_frame are consistent", {
  set.seed(4)
  for (i in 1:20) {
    a <- stats::rnorm(3)
    expect_equal(unname(gravity_in_sensor_frame(acc2q(a))), a / sqrt(sum(a^2)), tolerance = 1e-12)
  }
  expect_equal(unname(acc2q(c(0, 0, 0))), c(1, 0, 0, 0))
})

test_that("invalid inputs are rejected", {
  g <- matrix(0, 10, 3); a <- matrix(1, 10, 3)
  expect_error(madgwick(g, matrix(1, 10, 2), FREQ), "3 columns")
  expect_error(madgwick(g, matrix(1, 9, 3), FREQ), "3 columns")
  expect_error(madgwick(g, matrix(NA_real_, 10, 3), FREQ), "NA")
  expect_error(madgwick(g, a, 0), "frequency")
  expect_error(madgwick(g, a, FREQ, q0 = c(0, 0, 0, 0)), "q0")
  expect_error(mahony(g, a, FREQ, b0 = c(1, 2)), "b0")
  expect_error(ekf(g, a, FREQ, frame = "XYZ"), "frame")
  expect_error(ekf(g, a, FREQ, var_acc = -1), "var_acc")
})
