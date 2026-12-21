# Tests for find_imu_columns() and plot_imu_dg().
#
# The naming cases are shared with the Python tests
# (analysis/python/tests/test_plotting.py).

naming_cases <- list(
  list(c("time", "ax", "ay", "az", "gx", "gy", "gz"),
       list(acc = c("ax", "ay", "az"), gyr = c("gx", "gy", "gz"))),
  list(c("acc_x", "acc_y", "acc_z", "gyro_x", "gyro_y", "gyro_z"),
       list(acc = c("acc_x", "acc_y", "acc_z"), gyr = c("gyro_x", "gyro_y", "gyro_z"))),
  list(c("AccX", "AccY", "AccZ", "wx", "wy", "wz"),
       list(acc = c("AccX", "AccY", "AccZ"), gyr = c("wx", "wy", "wz"))),
  list(c("ax", "ay", "az", "gx", "gy", "gz", "AGx", "AGy", "AGz", "AnGx", "AnGy", "AnGz"),
       list(acc_g = c("AGx", "AGy", "AGz"), acc_ng = c("AnGx", "AnGy", "AnGz"))),
  list(c("ax", "ay", "az", "gx", "gy", "gz", "A_G_x", "A_G_y", "A_G_z", "A_nG_x", "A_nG_y", "A_nG_z"),
       list(acc_g = c("A_G_x", "A_G_y", "A_G_z"), acc_ng = c("A_nG_x", "A_nG_y", "A_nG_z"))),
  list(c("ax", "ay", "az", "gx", "gy", "gz", "A_Gx", "A_Gy", "A_Gz", "a_nGx", "a_nGy", "a_nGz"),
       list(acc_g = c("A_Gx", "A_Gy", "A_Gz"), acc_ng = c("a_nGx", "a_nGy", "a_nGz"))),
  list(c("ax", "ay", "az", "gx", "gy", "gz", "qx", "qy", "qz", "qw", "ax_G", "ay_G", "az_G", "ax_R", "ay_R", "az_R"),
       list(acc_g = c("ax_G", "ay_G", "az_G"), acc_ng = c("ax_R", "ay_R", "az_R"), quat = c("qw", "qx", "qy", "qz"))),
  list(c("ax", "ay", "az", "gx", "gy", "gz", "w", "x", "y", "z"),
       list(quat = c("w", "x", "y", "z"), acc_g = NULL)),
  list(c("ax", "ay", "gx", "gy", "gz"),
       list(acc = NULL, gyr = c("gx", "gy", "gz")))
)

test_that("find_imu_columns recognizes the naming conventions", {
  for (case in naming_cases) {
    found <- find_imu_columns(case[[1]])
    for (group in names(case[[2]])) {
      expect_identical(found[[group]], case[[2]][[group]], info = paste(group, paste(case[[1]], collapse = ",")))
    }
  }
})

test_that("find_imu_columns rejects ambiguous names", {
  expect_error(find_imu_columns(c("ax", "acc_x", "ay", "az")), "Several columns")
})

# 2 s of simulated rotation, with the EKF's quaternions and gravity
set.seed(0)
n_sim <- 600
i_sim <- 0:(n_sim - 1)
gyr_sim <- cbind(50 * sin(i_sim / 30), 30 * cos(i_sim / 40), stats::rnorm(n_sim, 0, 5))
acc_sim <- sweep(matrix(stats::rnorm(3 * n_sim, 0, 0.05), n_sim, 3), 2, c(0.1, -0.2, 1), "+")
imu_sim <- data.frame(ax = acc_sim[, 1], ay = acc_sim[, 2], az = acc_sim[, 3],
                      gx = gyr_sim[, 1], gy = gyr_sim[, 2], gz = gyr_sim[, 3])
q_sim <- ekf(gyr_sim * pi / 180, acc_sim, frequency = 300)
g_sim <- gravity_in_sensor_frame(q_sim)

panel_data <- function(widget, k) unlist(widget$x$data[[k + 1]])  # column k of a panel (after time)

test_that("plot_imu_dg draws 2 panels without gravity information", {
  w <- plot_imu_dg(imu_sim, sr = 300)
  expect_length(w, 2)
  expect_equal(panel_data(w[[1]], 1), imu_sim$ax)
  expect_equal(panel_data(w[[2]], 3), imu_sim$gz)
  expect_identical(w[[2]]$x$attrs$xlabel, "Time (s)")
})

test_that("plot_imu_dg draws 3 panels with gravity columns", {
  d <- cbind(imu_sim, AGx = g_sim[, 1], AGy = g_sim[, 2], AGz = g_sim[, 3])
  w <- plot_imu_dg(d)
  expect_length(w, 3)
  expect_length(w[[1]]$x$attrs$labels, 7)  # time, 3 raw, 3 gravitational
  expect_equal(panel_data(w[[1]], 4), unname(g_sim[, 1]))
  cols <- unlist(w[[1]]$x$attrs$colors)
  expect_false(any(cols[1:3] == cols[4:6]))  # raw acceleration in lighter colors
  expect_equal(panel_data(w[[2]], 1), imu_sim$ax - unname(g_sim[, 1]))
  expect_identical(w[[3]]$x$attrs$xlabel, "Sample")  # no time column, no sr
})

test_that("plot_imu_dg computes gravity from quaternions", {
  w <- plot_imu_dg(cbind(imu_sim, q_sim))
  expect_length(w, 3)
  expect_equal(panel_data(w[[1]], 5), unname(g_sim[, 2]))
})

test_that("plot_imu_dg uses the time of a ts and tlim", {
  x <- ts(as.matrix(imu_sim), frequency = 300, start = 0)
  w <- plot_imu_dg(x, tlim = c(0.5, 1))
  t <- unlist(w[[1]]$x$data[[1]])
  expect_equal(range(t), c(0.5, 1))
  expect_length(t, 151)
})

test_that("plot_imu_dg rejects data without angular velocity", {
  expect_error(plot_imu_dg(imu_sim[, names(imu_sim) != "gz"]), "angular velocity")
})

test_that("plot_imu_dg uses the gravity columns when quaternions are also present", {
  other_g <- 0.5 * unname(g_sim)  # differs from the gravity given by the quaternions
  q <- q_sim
  colnames(q) <- c("qw", "qx", "qy", "qz")
  d <- cbind(imu_sim, q,
             ax_G = other_g[, 1], ay_G = other_g[, 2], az_G = other_g[, 3],
             ax_R = imu_sim$ax - other_g[, 1], ay_R = imu_sim$ay - other_g[, 2], az_R = imu_sim$az - other_g[, 3])
  cols <- find_imu_columns(colnames(d))
  expect_identical(cols$quat, c("qw", "qx", "qy", "qz"))
  expect_identical(cols$acc_g, c("ax_G", "ay_G", "az_G"))
  w <- plot_imu_dg(d)
  expect_length(w, 3)
  expect_equal(panel_data(w[[1]], 4), other_g[, 1])
  expect_equal(panel_data(w[[2]], 1), d$ax_R)
})
