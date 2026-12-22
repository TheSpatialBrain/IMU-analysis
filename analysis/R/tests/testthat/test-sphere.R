# Tests for the sphere functions (R/sphere.R, R/sphere_plotting.R).
#
# fixtures/sphere_reference_*.csv.gz: results of the Python package
# (analysis/python/scripts/make_sphere_reference.py); the Python tests
# (tests/test_sphere.py) compare with the same files.

ref_file <- function(name) test_path("fixtures", paste0("sphere_reference_", name, ".csv.gz"))

# cartopy's LambertAzimuthalEqualArea(central_latitude = 90) on a unit sphere
cartopy_lat <- c(90, 60, 30, 0, 0, -30, -60, -89, 45)
cartopy_lon <- c(0, 0, 45, 90, -90, 180, -135, 10, 30)
cartopy_xy <- rbind(c(0, 0), c(0, -0.517638090205), c(0.707106781187, -0.707106781187),
                    c(1.414213562373, 0), c(-1.414213562373, 0), c(0, 1.732050807569),
                    c(-1.366025403784, 1.366025403784), c(0.347283131353, -1.969540509101),
                    c(0.382683432365, -0.662827148071))

random_directions <- function(n, seed = 1) {
  set.seed(seed)
  v <- matrix(stats::rnorm(3 * n), ncol = 3)
  v / sqrt(rowSums(v^2))
}

tri300 <- sphere_triangulation(300)


# Coordinates, projection, angles ----

test_that("laea_project matches cartopy, and laea_inverse inverts it", {
  v <- latitude_longitude_to_cartesian(cartopy_lat, cartopy_lon, degrees = TRUE)
  expect_equal(unname(laea_project(v)), cartopy_xy, tolerance = 1e-9)
  expect_equal(unname(laea_project(3.7 * v)), cartopy_xy, tolerance = 1e-9)
  expect_equal(unname(laea_project(c(0, 0, -1))), c(0, -2), tolerance = 1e-12)
  expect_true(all(is.nan(laea_project(c(0, 0, 0)))))
  u <- random_directions(1000)
  expect_equal(unname(laea_inverse(laea_project(u))), u, tolerance = 1e-10)
  expect_true(all(is.nan(laea_inverse(c(2.5, 0)))))
  r <- sqrt(rowSums(laea_project(random_directions(1e5, seed = 2))^2))
  for (radius in c(0.5, 1, sqrt(2), 1.8)) expect_lt(abs(mean(r < radius) - (radius / 2)^2), 0.006)
  expect_error(laea_project(c(1, 2)), "3D vectors")
})

test_that("coordinate conversions round-trip", {
  u <- random_directions(100)
  ll <- cartesian_to_latitude_longitude(u, degrees = TRUE)
  expect_equal(unname(latitude_longitude_to_cartesian(ll[, "latitude"], ll[, "longitude"], degrees = TRUE)), u,
               tolerance = 1e-12)
  p <- cartesian_to_polar(2 * u, degrees = TRUE)
  expect_equal(unname(p[, "r"]), rep(2, 100))
  expect_equal(unname(p[, "azimuth"]), unname(ll[, "longitude"]))
  expect_named(cartesian_to_latitude_longitude(c(0, 0, 1)), c("latitude", "longitude"))
})

test_that("angle_between", {
  expect_equal(angle_between(c(1, 0, 0), c(0, 2, 0)), 90)
  expect_equal(angle_between(c(1, 0, 0), c(-1, 0, 0), degrees = FALSE), pi)
  u <- random_directions(10, 3)
  v <- random_directions(10, 4)
  expect_equal(angle_between(u, v), acos(rowSums(u * v)) * 180 / pi, tolerance = 1e-10)
  expect_length(angle_between(u, c(0, 0, 1)), 10)
})

test_that("heading_vector agrees with gravity_in_sensor_frame", {
  set.seed(5)
  Q <- matrix(stats::rnorm(200), ncol = 4)
  Q <- Q / sqrt(rowSums(Q^2))
  H <- heading_vector(Q)
  expect_equal(unname(H[, 3]), unname(gravity_in_sensor_frame(Q)[, 1]), tolerance = 1e-12)
  H0 <- heading_vector(Q, first_sample_azimuth_zero = TRUE)
  expect_equal(unname(atan2(H0[1, 2], H0[1, 1])), 0, tolerance = 1e-12)
  expect_equal(H0[, 3], H[, 3], tolerance = 1e-12)
  expect_length(heading_vector(Q[1, ]), 3)
})


# Triangulation and histogram ----

test_that("fibonacci_sphere without poles", {
  expect_equal(unname(fibonacci_sphere(300)[c(1, 300), 3]), c(1, -1))
  p <- fibonacci_sphere(300, include_poles = FALSE)
  expect_equal(sort(unname(p[, 3])), seq(1 / 300 - 1, 1 - 1 / 300, length.out = 300))
})

test_that("sphere_triangulation geometry", {
  expect_s3_class(tri300, "sphere_triangulation")
  expect_equal(tri300$n_faces, 2 * 300 - 4)
  expect_equal(nrow(tri300$edges), 3 * 300 - 6)
  expect_equal(sum(tri300$face_areas), 4 * pi)
  for (n in c(4, 10, 50)) expect_equal(sphere_triangulation(n)$n_faces, 2 * n - 4)
  expect_error(sphere_triangulation(3))
  expect_output(print(tri300), "300 vertices, 596 faces")
})

test_that("sphere_face_index matches a brute-force test", {
  v <- random_directions(1500, 6) * stats::runif(1500, 0.1, 5)
  idx <- sphere_face_index(tri300, v, block_size = 400)
  inside <- vapply(seq_len(tri300$n_faces), function(f) {
    B <- solve(t(tri300$face_vertices[f, , ]), t(v))
    colSums(B >= -1e-12) == 3
  }, logical(1500))
  expect_true(all(rowSums(inside) == 1))
  expect_equal(idx, max.col(inside, ties.method = "first"))
  expect_equal(sphere_face_index(tri300, tri300$face_centroids[7, ]), 7L)
  expect_true(all(is.na(sphere_face_index(tri300, rbind(c(0, 0, 0), c(NA, 0, 1))))))
  expect_length(sphere_face_index(tri300, matrix(numeric(0), ncol = 3)), 0)
})

test_that("sphere_histogram counts and density", {
  v <- rbind(random_directions(20000, 7), c(0, 0, 0))
  counts <- sphere_histogram(tri300, v)
  expect_equal(sum(counts), 20000)
  dens <- sphere_histogram(tri300, v, density = TRUE)
  expect_equal(sum(dens * tri300$face_areas), 1)
  expect_equal(mean(dens), 1 / (4 * pi), tolerance = 0.05)
  expect_equal(sum(sphere_histogram(tri300, matrix(numeric(0), ncol = 3))), 0)
})


# Same results as the Python package ----

test_that("projection, faces, face index and heading match the Python package", {
  skip_if_not(file.exists(ref_file("faces")), "reference files not found")
  d <- utils::read.csv(ref_file("directions"))
  v <- as.matrix(d[, c("x", "y", "z")])
  expect_equal(unname(laea_project(v)), unname(as.matrix(d[, c("map_x", "map_y")])), tolerance = 1e-12)
  ll <- cartesian_to_latitude_longitude(v, degrees = TRUE)
  expect_equal(unname(ll[, "latitude"]), d$latitude, tolerance = 1e-10)
  expect_equal(unname(ll[, "longitude"]), d$longitude, tolerance = 1e-10)

  faces_sorted <- t(apply(tri300$faces, 1, sort))
  f <- utils::read.csv(ref_file("faces"))
  ord <- order(faces_sorted[, 1], faces_sorted[, 2], faces_sorted[, 3])
  expect_equal(unname(faces_sorted[ord, ]), unname(as.matrix(f[, c("v1", "v2", "v3")])), ignore_attr = TRUE)
  expect_equal(tri300$face_areas[ord], f$area, tolerance = 1e-12)
  expect_equal(unname(faces_sorted[sphere_face_index(tri300, v), ]),
               unname(as.matrix(d[, c("face_v1", "face_v2", "face_v3")])), ignore_attr = TRUE)

  h <- utils::read.csv(ref_file("heading"))
  Q <- as.matrix(h[, c("qw", "qx", "qy", "qz")])
  expect_equal(unname(heading_vector(Q)), unname(as.matrix(h[, c("hx", "hy", "hz")])), tolerance = 1e-12)
  expect_equal(unname(heading_vector(Q, first_sample_azimuth_zero = TRUE)),
               unname(as.matrix(h[, c("h0x", "h0y", "h0z")])), tolerance = 1e-12)
})


# Plots (base graphics) ----

with_null_device <- function(code) {
  grDevices::pdf(NULL)
  on.exit(grDevices::dev.off())
  force(code)
}

test_that("sphere maps draw", {
  with_null_device({
    expect_null(sphere_map(main = "test"))
    usr <- graphics::par("usr")
    pin <- graphics::par("pin")
    expect_equal(diff(usr[1:2]) / pin[1], diff(usr[3:4]) / pin[2], tolerance = 1e-6)  # equal scales
    # a path crossing near -z jumps across the map: broken by NA
    v <- latitude_longitude_to_cartesian(c(-80, -85, -85, -80), c(80, 89, -89, -100), degrees = TRUE)
    expect_true(anyNA(plot_sphere_map(v)))
    expect_false(anyNA(plot_sphere_map(v, max_jump = NULL)))
    expect_equal(nrow(plot_sphere_map_gradient(random_directions(20), palette = c("#B878FF", "#4A3066"))), 20)
    expect_equal(nrow(scatter_sphere_map(random_directions(5))), 5)
    polys <- fill_sphere_map_faces(tri300$face_vertices[1:10, , ], col = "red", n_edge = 4)
    expect_length(polys, 10)
    expect_equal(nrow(polys[[1]]), 12)
  })
})

test_that("plot_spherical_histogram draws maps and 3D views", {
  dens <- sphere_histogram(tri300, random_directions(5000, 8), density = TRUE)
  expect_equal(sum(.contains_south_pole(tri300$face_vertices)), 1)
  with_null_device({
    cols <- plot_spherical_histogram(tri300, dens, main = "test")
    expect_length(cols, tri300$n_faces)
    expect_false(anyNA(cols))
    plot_spherical_histogram(tri300, dens, add = TRUE, colorbar = FALSE)
    plot_spherical_histogram(tri300, dens, kind = "3d", phi = 40)
  })
  expect_error(plot_spherical_histogram(tri300, dens[-1]), "one value per face")
})

test_that("3D helpers draw with the base engine", {
  with_null_device({
    pm <- new_plot_3d(theta = 30, phi = 20, main = "test")
    expect_equal(dim(pm), c(4L, 4L))
    usr <- graphics::par("usr")
    expect_equal(mean(usr[3:4]), 0, tolerance = 1e-6)  # centred on the origin
    expect_null(plot_sphere_3d(alpha = 0.1, wire = TRUE))
    expect_null(plot_xyz_3d())
    expect_null(plot_xyz_3d(arrows = TRUE, length = 1.3))
    expect_null(plot_arrow_3d(c(0, 0, 1)))
    expect_null(plot_faces_3d(tri300$face_vertices[1:20, , ], col = "grey"))
    expect_null(plot_gradient(random_directions(10)))
    expect_equal(plot_quaternion_3d(c(cos(pi / 12), 0, 0, sin(pi / 12))), pi / 6)
    expect_null(plot_quaternion_3d(c(0, 1, 0, 0)))
    expect_error(plot_quaternion_3d(c(0.5, 0.5, 0, 0)), "vector")
    graphics::plot(1:5)
    expect_null(plot_gradient(cbind(1:5, 1:5), palette = c("red", "blue")))
  })
})

test_that("the rgl engine draws, if rgl is installed", {
  skip_if_not_installed("rgl")
  withr_opt <- options(rgl.useNULL = TRUE)
  on.exit(options(withr_opt))
  new_plot_3d(engine = "rgl", main = "test")
  expect_null(plot_sphere_3d(alpha = 0.1))
  expect_null(plot_xyz_3d())
  expect_null(plot_xyz_3d(arrows = TRUE))
  expect_null(plot_faces_3d(tri300$face_vertices[1:20, , ], col = "grey"))
  expect_null(plot_gradient(random_directions(10)))
  expect_equal(plot_quaternion_3d(c(cos(pi / 12), 0, 0, sin(pi / 12))), pi / 6)
  dens <- sphere_histogram(tri300, random_directions(2000, 9), density = TRUE)
  plot_spherical_histogram(tri300, dens, kind = "3d", engine = "rgl")
  rgl::close3d()
})

test_that("engine = 'rgl' without rgl gives a clear error", {
  skip_if(requireNamespace("rgl", quietly = TRUE), "rgl is installed")
  expect_error(new_plot_3d(engine = "rgl"), "needs the rgl package")
})
