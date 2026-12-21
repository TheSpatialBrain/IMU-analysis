# Tests for interpolate_saturated().
#
# The reference values are shared with the Python tests
# (analysis/python/tests/test_preprocessing.py), so that both implementations
# give the same results.

# Signals clipped at +/-1000, as a gyroscope set to +/-1000 deg/s: only the
# first column saturates.
t_ref <- 0:999
true_ref <- cbind(
  1200 * sin(2 * pi * t_ref / 200),
  800 * cos(2 * pi * t_ref / 150),
  300 * sin(2 * pi * t_ref / 90)
)
clipped_ref <- pmin(pmax(true_ref, -1000), 1000)

# Interpolated values of the first column (natural cubic spline), also checked in Python
reference <- c(`50` = 1193.4357205058636, `52` = 1191.2092492440754,
               `150` = -1193.4357205058643, `151` = -1192.879102690417)

test_that("interpolate_saturated matches the reference values", {
  out <- interpolate_saturated(clipped_ref, threshold = 999)
  rows <- as.integer(names(reference)) + 1  # sample i is row i + 1
  expect_lt(max(abs(out[rows, 1] - reference)), 1e-9)
})

test_that("only saturated samples change", {
  out <- interpolate_saturated(clipped_ref, threshold = 999)
  saturated <- abs(clipped_ref) > 999
  expect_true(any(saturated[, 1]))
  expect_false(any(saturated[, 2:3]))
  expect_identical(out[!saturated], clipped_ref[!saturated])
})

test_that("interpolate_saturated recovers the clipped signal", {
  out <- interpolate_saturated(clipped_ref, threshold = 999)
  saturated <- abs(clipped_ref) > 999
  expect_lt(abs(max(abs(clipped_ref[saturated] - true_ref[saturated])) - 200), 1)
  expect_lt(max(abs(out[saturated] - true_ref[saturated])), 10)
})

test_that("interpolate_saturated keeps the type, names and dimensions", {
  df <- as.data.frame(clipped_ref)
  names(df) <- c("gx", "gy", "gz")
  out_df <- interpolate_saturated(df, threshold = 999)
  expect_s3_class(out_df, "data.frame")
  expect_identical(names(out_df), c("gx", "gy", "gz"))
  expect_equal(as.matrix(out_df), interpolate_saturated(clipped_ref, threshold = 999),
               ignore_attr = TRUE)

  out_vec <- interpolate_saturated(clipped_ref[, 1], threshold = 999)
  expect_null(dim(out_vec))
  expect_length(out_vec, 1000)
  expect_identical(out_vec, interpolate_saturated(clipped_ref, threshold = 999)[, 1])
})

test_that("without saturation, the data are unchanged", {
  expect_identical(interpolate_saturated(clipped_ref[, 2:3], threshold = 999), clipped_ref[, 2:3])
})

test_that("interpolate_saturated rejects invalid input", {
  expect_error(interpolate_saturated(c(2000, 0, 1, 2), 999), "first and last")
  expect_error(interpolate_saturated(c(0, 1, 2, 2000), 999), "first and last")
  expect_error(interpolate_saturated(c(0, NA, 2), 999), "NA")
  expect_error(interpolate_saturated(c(0, 1, 2), 0), "threshold")
  expect_error(interpolate_saturated(c(0, 1, 2), Inf), "threshold")
})
