# Tests for subtract_offsets() and the offsets argument of load_imu().
#
# The reference values are shared with the Python tests
# (analysis/python/tests/test_preprocessing.py).

small <- data.frame(
  time = c(0, 0.1, 0.2),
  ax = c(0.10, 0.50, -1.00), ay = c(0.00, 0.20, 0.30), az = c(1.00, 0.90, 0.10),
  gx = c(1, 2, 3), gy = c(0, -1, 4), gz = c(10, 10, 10),
  temp = c(25, 25, 25)
)
offsets_ref <- rbind(
  acc = c(offset.x = 0.1, offset.y = -0.2, offset.z = 0.05, stretch.x = 1.1, stretch.y = 0.9, stretch.z = 1.0),
  gyr = c(offset.x = 1, offset.y = 2, offset.z = 3, stretch.x = NA, stretch.y = NA, stretch.z = NA)
)
expected_acc <- rbind(c(0, 0.18, 0.95), c(0.44, 0.36, 0.85), c(-1.21, 0.45, 0.05))
expected_gyr <- rbind(c(0, -2, 7), c(1, -3, 7), c(2, 2, 7))

test_that("subtract_offsets applies offsets and stretch factors", {
  out <- subtract_offsets(small, offsets_ref)
  expect_lt(max(abs(as.matrix(out[, c("ax", "ay", "az")]) - expected_acc)), 1e-12)
  expect_lt(max(abs(as.matrix(out[, c("gx", "gy", "gz")]) - expected_gyr)), 1e-12)
})

test_that("subtract_offsets works without stretch factors", {
  out <- subtract_offsets(small, offsets_ref[, c("offset.x", "offset.y", "offset.z")])
  expected <- sweep(as.matrix(small[, c("ax", "ay", "az")]), 2, c(0.1, -0.2, 0.05))
  expect_lt(max(abs(as.matrix(out[, c("ax", "ay", "az")]) - expected)), 1e-12)
})

test_that("subtract_offsets keeps the class and the other columns", {
  out <- subtract_offsets(small, offsets_ref)
  expect_s3_class(out, "data.frame")
  expect_identical(names(out), names(small))
  expect_identical(out$time, small$time)
  expect_identical(out$temp, small$temp)

  m <- subtract_offsets(as.matrix(small), offsets_ref)
  expect_true(is.matrix(m))
  expect_equal(unname(m[, c("ax", "ay", "az")]), expected_acc, tolerance = 1e-12)

  x <- ts(as.matrix(small[, -1]), frequency = 300, start = 0)
  out_ts <- subtract_offsets(x, offsets_ref)
  expect_s3_class(out_ts, "ts")
  expect_identical(tsp(out_ts), tsp(x))
  expect_equal(unname(out_ts[, c("gx", "gy", "gz")]), expected_gyr, tolerance = 1e-12, ignore_attr = TRUE)
})

test_that("subtract_offsets rejects invalid offsets", {
  expect_error(subtract_offsets(small, offsets_ref["acc", , drop = FALSE]), "rows 'acc' and 'gyr'")
  expect_error(subtract_offsets(small, offsets_ref[, -6]), "stretch")
  bad <- offsets_ref
  bad["acc", "stretch.x"] <- NA
  expect_error(subtract_offsets(small, bad), "stretch factors")
  expect_error(subtract_offsets(small[, names(small) != "gz"], offsets_ref), "no column")
})

test_that("load_imu subtracts the offsets before remapping", {
  fname <- test_path("..", "..", "..", "..", "data", "calibration_data.txt")
  skip_if_not(file.exists(fname), "calibration_data.txt not found")
  load <- function(...) {
    out <- NULL
    utils::capture.output(out <- suppressWarnings(load_imu(fname, verbose = FALSE, ...)))
    out
  }
  raw <- load(remap = FALSE)
  expect_equal(load(remap = FALSE, offsets = offsets_ref), subtract_offsets(raw, offsets_ref), tolerance = 0)

  expected <- as.matrix(subtract_offsets(raw, offsets_ref))
  invmat <- diag(c(1, -1, -1))
  for (cols in list(c("ax", "ay", "az"), c("gx", "gy", "gz"))) {
    expected[, cols] <- apply_invmatrix(rotate_V_CCW_about_z(expected[, cols], pi / 4), invmat)
  }
  mapped <- load(remap = TRUE, offsets = offsets_ref)
  expect_equal(unclass(mapped)[, c("ax", "ay", "az", "gx", "gy", "gz")],
               expected[, c("ax", "ay", "az", "gx", "gy", "gz")], ignore_attr = TRUE, tolerance = 0)
})
