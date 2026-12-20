# Shared helpers for the accelerometer calibration tests.
#
# The sensor model inverted by fit_acc_calibration() is:
#   true gravity (unit norm, in g) = stretch * (measured - offset),
# so a sensor with offset `o` and stretch `s` reads measured = gravity / s + o.

TRUE_OFFSETS <- c(0.025, -0.018, 0.031)
TRUE_STRETCH <- c(1.02, 0.97, 1.01)

# Simulate per-hold mean accelerometer readings for given gravity directions
# (one row per hold).
make_holds <- function(directions,
                       offsets = TRUE_OFFSETS,
                       stretch = TRUE_STRETCH,
                       noise_g = 0,
                       seed = 0) {
  gravity <- directions / sqrt(rowSums(directions^2))
  measured <- sweep(sweep(gravity, 2, stretch, "/"), 2, offsets, "+")
  if (noise_g > 0) {
    set.seed(seed)
    measured <- measured + matrix(stats::rnorm(length(measured), 0, noise_g), nrow(measured))
  }
  unname(measured)
}
