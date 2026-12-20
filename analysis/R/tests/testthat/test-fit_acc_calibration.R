# Tests for the accelerometer calibration fit (fit_acc_calibration()).
# Each test builds synthetic holds from known offsets and stretch factors and
# checks that the fit recovers them. Same tests as the Python package
# (analysis/python/tests/test_fit_acc_calibration.py).

fit_acc_calibration <- imuAnalysis:::fit_acc_calibration

test_that("recovers offsets and stretch factors without noise", {
  holds <- make_holds(fibonacci_sphere(27))
  fit <- fit_acc_calibration(holds, stretch = TRUE)

  expect_equal(fit$params[1:3], TRUE_OFFSETS, tolerance = 1e-8)
  expect_equal(fit$params[4:6], TRUE_STRETCH, tolerance = 1e-8)
  expect_lt(fit$max_abs, 1e-8)
  expect_equal(fit$n_holds, 27L)
})

test_that("recovers offsets and stretch factors with 1 mg noise", {
  holds <- make_holds(fibonacci_sphere(27), noise_g = 0.001)
  fit <- fit_acc_calibration(holds, stretch = TRUE)

  expect_true(all(abs(fit$params[1:3] - TRUE_OFFSETS) < 0.002))
  expect_true(all(abs(fit$params[4:6] - TRUE_STRETCH) < 0.005))
  # The true values should lie within a few standard errors of the estimates
  expect_true(all(abs(fit$params - c(TRUE_OFFSETS, TRUE_STRETCH)) < 4 * fit$std_errors))
})

test_that("fits offsets only", {
  holds <- make_holds(fibonacci_sphere(12), stretch = c(1, 1, 1))
  fit <- fit_acc_calibration(holds, stretch = FALSE)

  expect_length(fit$params, 3)
  expect_equal(fit$params, TRUE_OFFSETS, tolerance = 1e-8)
})

test_that("stretch fit is never worse than offsets only", {
  # The stretch model contains the offsets-only model (stretch = 1), so its
  # residuals can only be smaller. The previous Nelder-Mead fit broke this.
  holds <- make_holds(fibonacci_sphere(27), noise_g = 0.001)
  rms_offsets <- fit_acc_calibration(holds, stretch = FALSE)$rms
  rms_stretch <- fit_acc_calibration(holds, stretch = TRUE)$rms

  expect_lte(rms_stretch, rms_offsets + 1e-12)
})

test_that("too few holds raises an error", {
  n_min <- c(offsets = imuAnalysis:::MIN_HOLDS_OFFSET, stretch = imuAnalysis:::MIN_HOLDS_STRETCH)
  expect_error(
    fit_acc_calibration(make_holds(fibonacci_sphere(n_min[["offsets"]] - 1)), stretch = FALSE),
    "immobility periods"
  )
  expect_error(
    fit_acc_calibration(make_holds(fibonacci_sphere(n_min[["stretch"]] - 1)), stretch = TRUE),
    "immobility periods"
  )
})

test_that("warns when axes never point up or down", {
  # Gravity directions with the sensor mounted at 45 deg about z, as on the
  # rig: x and y never exceed about 0.71 g.
  angles <- seq(0, 2 * pi, length.out = 28)[-28]
  directions <- cbind(cos(angles) / sqrt(2), cos(angles) / sqrt(2), sin(angles))
  directions <- rbind(directions, c(0.5, -0.5, sqrt(0.5)), c(-0.5, 0.5, -sqrt(0.5)))
  holds <- make_holds(directions, stretch = c(1, 1, 1))

  expect_warning(fit_acc_calibration(holds, stretch = FALSE), "x, y never reach")
})

test_that("rejects input without 3 columns", {
  expect_error(fit_acc_calibration(matrix(0, 10, 2)), "3 columns")
})
