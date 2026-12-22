# Geometry of 3D directions on the unit sphere ----
#
# Same functions and results as the Python module imu_analysis.sphere.
# Adapted from angle_visualization (https://github.com/rfayat/angle_visualization),
# Copyright (c) 2021 Romain Fayat, MIT License, and from DISSeCT
# (https://github.com/rfayat/DISSeCT), Copyright (c) 2023 Romain Fayat, MIT
# License: see inst/THIRD_PARTY_LICENSES.md.

# Matrix of 3D vectors (one per row) from a matrix, data frame or length-3 vector
.as_vectors <- function(v, arg = "v") {
  single <- is.null(dim(v))
  m <- if (single) matrix(as.numeric(v), nrow = 1) else as.matrix(v)
  storage.mode(m) <- "double"
  if (ncol(m) != 3) {
    stop(sprintf("`%s` must hold 3D vectors (3 columns, or a vector of length 3).", arg), call. = FALSE)
  }
  dimnames(m) <- NULL
  list(m = m, single = single)
}

.cross <- function(a, b) {
  cbind(a[, 2] * b[, 3] - a[, 3] * b[, 2],
        a[, 3] * b[, 1] - a[, 1] * b[, 3],
        a[, 1] * b[, 2] - a[, 2] * b[, 1])
}

.out <- function(m, single, names) {
  colnames(m) <- names
  if (single) m[1, ] else m
}


# Coordinates ----

#' Spherical Coordinates of 3D Vectors
#'
#' \code{cartesian_to_polar()} gives the norm, the inclination (angle from
#' +z, in \eqn{[0, \pi]}) and the azimuth (angle of the projection on the xy
#' plane from +x towards +y, in \eqn{[-\pi, \pi]}).
#' \code{cartesian_to_latitude_longitude()} gives the latitude
#' (\eqn{\pi/2} - inclination: 90 deg at +z, -90 deg at -z) and the longitude
#' (the azimuth), with +z as the north pole.
#' \code{latitude_longitude_to_cartesian()} gives back unit vectors.
#'
#' Same as the functions of the same names in the Python package
#' \code{imu_analysis}.
#'
#' @param v 3D vectors: numeric matrix or data frame with 3 columns (x, y, z),
#'   or a numeric vector of length 3.
#' @param latitude,longitude Numeric vectors of the same length.
#' @param degrees Logical (default \code{FALSE}): angles in degrees instead
#'   of radians.
#'
#' @return A matrix with one row per vector and columns \code{r},
#'   \code{inclination}, \code{azimuth} (\code{cartesian_to_polar()}),
#'   \code{latitude}, \code{longitude}
#'   (\code{cartesian_to_latitude_longitude()}) or \code{x}, \code{y},
#'   \code{z} (\code{latitude_longitude_to_cartesian()}); a named vector for a
#'   single vector.
#'
#' @examples
#' cartesian_to_latitude_longitude(c(1, 0, 1), degrees = TRUE)
#' latitude_longitude_to_cartesian(45, 0, degrees = TRUE)
#'
#' @seealso \code{laea_project()}
#' @name sphere_coordinates
NULL

#' @rdname sphere_coordinates
#' @export
cartesian_to_polar <- function(v, degrees = FALSE) {
  a <- .as_vectors(v)
  m <- a$m
  r <- sqrt(rowSums(m^2))
  inclination <- suppressWarnings(acos(pmin(1, pmax(-1, m[, 3] / r))))
  azimuth <- atan2(m[, 2], m[, 1])
  if (degrees) {
    inclination <- inclination * 180 / pi
    azimuth <- azimuth * 180 / pi
  }
  .out(cbind(r, inclination, azimuth), a$single, c("r", "inclination", "azimuth"))
}

#' @rdname sphere_coordinates
#' @export
cartesian_to_latitude_longitude <- function(v, degrees = FALSE) {
  a <- .as_vectors(v)
  p <- cartesian_to_polar(a$m)
  latitude <- pi / 2 - p[, "inclination"]
  longitude <- p[, "azimuth"]
  if (degrees) {
    latitude <- latitude * 180 / pi
    longitude <- longitude * 180 / pi
  }
  .out(cbind(latitude, longitude), a$single, c("latitude", "longitude"))
}

#' @rdname sphere_coordinates
#' @export
latitude_longitude_to_cartesian <- function(latitude, longitude, degrees = FALSE) {
  lat <- as.numeric(latitude)
  lon <- as.numeric(longitude)
  if (degrees) {
    lat <- lat * pi / 180
    lon <- lon * pi / 180
  }
  m <- cbind(cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat))
  .out(m, length(lat) == 1, c("x", "y", "z"))
}


# Lambert azimuthal equal-area projection ----

#' Equal-Area Map Projection of 3D Directions
#'
#' Projects 3D directions on a flat map with the Lambert azimuthal equal-area
#' projection centred on +z, and back. The vectors are normalized, then
#' mapped to a disc of radius 2: +z at the centre, the equator (xy plane) on
#' the circle of radius \eqn{\sqrt{2}}, and -z (the south pole) on the outer
#' circle. Equal areas on the sphere have equal areas on the map, which makes
#' the map suitable for density plots (\code{plot_spherical_histogram()}).
#' The orientation is that of cartopy's
#' \code{LambertAzimuthalEqualArea(central_latitude = 90)} on a unit sphere:
#' longitude 0 (+x) points down and longitude 90 deg (+y) to the right.
#'
#' Same as \code{laea_project()} / \code{laea_inverse()} in the Python package
#' \code{imu_analysis}.
#'
#' @param v 3D vectors (their norm is ignored): matrix with 3 columns, or a
#'   vector of length 3.
#' @param xy Map coordinates: matrix with 2 columns, or a vector of length 2.
#'
#' @return \code{laea_project()}: matrix with columns \code{x}, \code{y}
#'   (zero vectors give \code{NaN}). \code{laea_inverse()}: unit vectors,
#'   matrix with columns \code{x}, \code{y}, \code{z} (\code{NaN} outside the
#'   disc of radius 2).
#'
#' @examples
#' laea_project(rbind(c(0, 0, 1), c(1, 0, 0), c(0, 0, -1)))
#'
#' @seealso \code{sphere_map()}
#' @export
laea_project <- function(v) {
  a <- .as_vectors(v)
  u <- a$m / sqrt(rowSums(a$m^2))
  rho <- sqrt(pmax(0, 2 * (1 - u[, 3])))  # = 2 sin(colatitude / 2)
  lon <- atan2(u[, 2], u[, 1])  # the poles get longitude 0, as in cartopy
  .out(cbind(rho * sin(lon), -rho * cos(lon)), a$single, c("x", "y"))
}

#' @rdname laea_project
#' @export
laea_inverse <- function(xy) {
  single <- is.null(dim(xy))
  m <- if (single) matrix(as.numeric(xy), nrow = 1) else as.matrix(xy)
  rho <- sqrt(m[, 1]^2 + m[, 2]^2)
  z <- 1 - rho^2 / 2
  r_xy <- sqrt(pmax(0, 1 - z^2))
  scale <- ifelse(rho > 0, r_xy / ifelse(rho > 0, rho, 1), 0)
  out <- cbind(-scale * m[, 2], scale * m[, 1], z)
  out[rho > 2 + 1e-12, ] <- NaN
  .out(out, single, c("x", "y", "z"))
}


# Angles ----

#' Angle Between Vectors
#'
#' Angle between two vectors, or between the rows of two matrices (a single
#' vector is compared with every row of the other matrix).
#'
#' Same as \code{angle_between()} in the Python package \code{imu_analysis}
#' (\code{get_angle()} in DISSeCT).
#'
#' @param u,v 3D vectors: matrices with 3 columns or vectors of length 3.
#' @param degrees Logical (default \code{TRUE}): degrees instead of radians.
#'
#' @return Numeric vector of angles.
#'
#' @examples
#' angle_between(c(1, 0, 0), c(0, 2, 0))
#'
#' @export
angle_between <- function(u, v, degrees = TRUE) {
  a <- .as_vectors(u, "u")$m
  b <- .as_vectors(v, "v")$m
  if (nrow(a) == 1 && nrow(b) > 1) a <- a[rep(1, nrow(b)), , drop = FALSE]
  if (nrow(b) == 1 && nrow(a) > 1) b <- b[rep(1, nrow(a)), , drop = FALSE]
  if (nrow(a) != nrow(b)) stop("`u` and `v` must have the same number of rows.", call. = FALSE)
  cosine <- rowSums(a * b) / (sqrt(rowSums(a^2)) * sqrt(rowSums(b^2)))
  # Clip: rounding can push the normalized dot product slightly beyond +-1
  angle <- acos(pmin(1, pmax(-1, cosine)))
  if (degrees) angle * 180 / pi else angle
}

#' Heading Vector from AHRS Quaternions
#'
#' Direction of the IMU's x axis in the Earth frame. With the IMU on the head
#' (x pointing forward), this is the direction the head points to, in 3D: its
#' azimuth (projection on the horizontal plane) gives the heading, its
#' elevation the pitch. Without a magnetometer the azimuth is relative and
#' drifts with the gyroscope bias around the vertical. Its vertical component
#' equals the x component of \code{gravity_in_sensor_frame()}.
#'
#' Same as \code{heading_vector()} in the Python package \code{imu_analysis}
#' (\code{get_azimuth_estimate()} in DISSeCT, which takes quaternions in the
#' order x, y, z, w).
#'
#' @param Q Quaternions \code{(w, x, y, z)} rotating the sensor frame to the
#'   Earth frame, as returned by \code{madgwick()}, \code{mahony()} and
#'   \code{ekf()}: matrix with 4 columns, or a vector of length 4.
#' @param first_sample_azimuth_zero Logical (default \code{FALSE}). Rotate
#'   all vectors around the vertical so that the first one has azimuth 0
#'   (points towards +x, keeping its elevation).
#'
#' @return Matrix with columns \code{x}, \code{y}, \code{z} (a named vector
#'   for a single quaternion).
#'
#' @examples
#' heading_vector(c(cos(pi / 8), 0, 0, sin(pi / 8)))  # 45 deg around z
#'
#' @seealso \code{gravity_in_sensor_frame()}
#' @export
heading_vector <- function(Q, first_sample_azimuth_zero = FALSE) {
  single <- is.null(dim(Q))
  q <- if (single) matrix(as.numeric(Q), nrow = 1) else as.matrix(Q)
  if (ncol(q) != 4) stop("`Q` must have 4 columns (w, x, y, z).", call. = FALSE)
  q <- q / sqrt(rowSums(q^2))
  w <- q[, 1]; x <- q[, 2]; y <- q[, 3]; z <- q[, 4]
  # First column of the rotation matrix R(q): the sensor's x axis in the Earth frame
  h <- cbind(1 - 2 * (y^2 + z^2), 2 * (x * y + w * z), 2 * (x * z - w * y))
  if (first_sample_azimuth_zero && nrow(h) > 0) {
    a <- atan2(h[1, 2], h[1, 1])
    h <- cbind(cos(a) * h[, 1] + sin(a) * h[, 2], -sin(a) * h[, 1] + cos(a) * h[, 2], h[, 3])
  }
  .out(h, single, c("x", "y", "z"))
}


# Triangulated sphere and spherical histogram ----

# Faces of the convex hull of points on the unit sphere (a Delaunay
# triangulation of the sphere). Candidate triangles join each point to pairs of
# its k nearest neighbours; a candidate is a face if all the points lie on one
# side of its plane. The result is checked (2n - 4 faces covering 4 pi sr) and
# k increased if needed.
.sphere_hull <- function(P, tol = 1e-10) {
  n <- nrow(P)
  D <- tcrossprod(P)  # cosines between points: nearest = largest
  for (k in unique(pmin(c(8, 12, 20), n - 1))) {
    nb <- t(apply(D, 1, function(d) order(d, decreasing = TRUE)[2:(k + 1)]))
    pairs <- utils::combn(k, 2)
    # apply() returns one column per point: as.vector() keeps the points in order
    cand <- cbind(rep(seq_len(n), each = ncol(pairs)),
                  as.vector(apply(nb, 1, function(r) r[pairs[1, ]])),
                  as.vector(apply(nb, 1, function(r) r[pairs[2, ]])))
    cand <- unique(t(apply(cand, 1, sort)))
    a <- P[cand[, 1], , drop = FALSE]
    b <- P[cand[, 2], , drop = FALSE]
    c <- P[cand[, 3], , drop = FALSE]
    normal <- .cross(b - a, c - a)
    offset <- rowSums(normal * a)
    is_face <- logical(nrow(cand))
    for (s in seq(1, nrow(cand), by = 5000)) {
      rows <- s:min(nrow(cand), s + 4999)
      side <- normal[rows, , drop = FALSE] %*% t(P) - offset[rows]
      is_face[rows] <- rowSums(side > tol) == 0 | rowSums(side < -tol) == 0
    }
    faces <- cand[is_face, , drop = FALSE]
    if (nrow(faces) == 2 * n - 4) {
      return(faces)
    }
  }
  stop("Could not triangulate the sphere.", call. = FALSE)
}

#' Triangulated Sphere and Spherical Histogram
#'
#' \code{sphere_triangulation()} divides the unit sphere into triangles of
#' nearly equal areas: the vertices are a Fibonacci lattice
#' (\code{fibonacci_sphere(n_points, include_poles = FALSE)}) and the faces
#' the triangles of its convex hull (a Delaunay triangulation of the sphere),
#' about \code{2 * n_points} faces. \code{sphere_face_index()} gives the face
#' each direction falls in, and \code{sphere_histogram()} counts the
#' directions per face.
#'
#' The faces are the same as those of \code{SphereTriangulation} in the
#' Python package \code{imu_analysis} (in another order), and so are the
#' histograms. They replace \code{Delaunay_Sphere} of angle_visualization.
#'
#' @param n_points Integer (default 300), number of vertices. More vertices
#'   give smaller faces: a face spans about \eqn{\sqrt{2\pi / n}} rad (8.3 deg
#'   for 300 points).
#' @param tri A \code{sphere_triangulation} object.
#' @param v Directions (their norm is ignored): matrix with 3 columns or a
#'   vector of length 3. Zero or non-finite vectors are ignored (face
#'   \code{NA}).
#' @param density Logical (default \code{FALSE}). Return a probability
#'   density per steradian instead of counts: counts divided by the face area
#'   and the number of directions, so that \code{sum(density * tri$face_areas)
#'   == 1}. The faces have nearly equal areas, but not exactly: use the
#'   density to compare faces.
#' @param block_size Integer, number of vectors processed at once.
#' @param x A \code{sphere_triangulation} object (print method).
#' @param ... Unused.
#'
#' @return \code{sphere_triangulation()}: an object of class
#'   \code{sphere_triangulation}, a list with
#'   \describe{
#'     \item{\code{vertices}}{Matrix (\code{n_points} x 3).}
#'     \item{\code{faces}}{Integer matrix (\code{n_faces} x 3) of vertex
#'       indices, counter-clockwise seen from outside.}
#'     \item{\code{face_vertices}}{Array (\code{n_faces} x 3 vertices x 3
#'       coordinates).}
#'     \item{\code{face_centroids}}{Unit vectors through the face centres.}
#'     \item{\code{face_areas}}{Solid angles (sr), summing to \eqn{4\pi}.}
#'     \item{\code{edges}}{Integer matrix of connected vertex pairs.}
#'     \item{\code{n_faces}}{Number of faces.}
#'   }
#'   \code{sphere_face_index()}: integer vector of face indices.
#'   \code{sphere_histogram()}: numeric vector, one value per face.
#'
#' @examples
#' tri <- sphere_triangulation(300)
#' tri
#' set.seed(1)
#' v <- matrix(rnorm(3000), ncol = 3)
#' counts <- sphere_histogram(tri, v)
#' density <- sphere_histogram(tri, v, density = TRUE)
#' sum(density * tri$face_areas)  # 1
#'
#' @seealso \code{plot_spherical_histogram()}
#' @export
sphere_triangulation <- function(n_points = 300) {
  if (!is.numeric(n_points) || length(n_points) != 1 || n_points < 4) {
    stop("`n_points` must be an integer >= 4.", call. = FALSE)
  }
  P <- unname(fibonacci_sphere(as.integer(n_points), include_poles = FALSE))
  faces <- .sphere_hull(P)
  # Orient counter-clockwise seen from outside, smallest index first, sorted
  a <- P[faces[, 1], , drop = FALSE]
  b <- P[faces[, 2], , drop = FALSE]
  c <- P[faces[, 3], , drop = FALSE]
  flip <- rowSums(.cross(b - a, c - a) * (a + b + c)) < 0
  faces[flip, ] <- faces[flip, c(1, 3, 2)]
  faces <- t(apply(faces, 1, function(f) { i <- which.min(f); f[c(i, i %% 3 + 1, (i + 1) %% 3 + 1)] }))
  faces <- faces[order(faces[, 1], faces[, 2], faces[, 3]), , drop = FALSE]
  storage.mode(faces) <- "integer"

  a <- P[faces[, 1], , drop = FALSE]
  b <- P[faces[, 2], , drop = FALSE]
  c <- P[faces[, 3], , drop = FALSE]
  normal <- .cross(b - a, c - a)
  normal <- normal / sqrt(rowSums(normal^2))
  centroids <- a + b + c
  # Solid angle of the spherical triangles (Van Oosterom & Strackee, 1983)
  numerator <- abs(rowSums(a * .cross(b, c)))
  denominator <- 1 + rowSums(a * b) + rowSums(b * c) + rowSums(c * a)
  face_vertices <- array(NA_real_, dim = c(nrow(faces), 3, 3))
  face_vertices[, 1, ] <- a
  face_vertices[, 2, ] <- b
  face_vertices[, 3, ] <- c
  pairs <- rbind(faces[, 1:2], faces[, 2:3], faces[, c(3, 1)])
  edges <- unique(t(apply(pairs, 1, sort)))
  structure(list(
    vertices = P,
    faces = faces,
    face_vertices = face_vertices,
    face_centroids = centroids / sqrt(rowSums(centroids^2)),
    face_areas = 2 * atan2(numerator, denominator),
    edges = edges[order(edges[, 1], edges[, 2]), , drop = FALSE],
    n_faces = nrow(faces),
    normals = normal,
    offsets = rowSums(normal * a)
  ), class = "sphere_triangulation")
}

#' @rdname sphere_triangulation
#' @export
print.sphere_triangulation <- function(x, ...) {
  cat(sprintf("sphere_triangulation: %d vertices, %d faces\n", nrow(x$vertices), x$n_faces))
  invisible(x)
}

#' @rdname sphere_triangulation
#' @export
sphere_face_index <- function(tri, v, block_size = 20000) {
  m <- .as_vectors(v)$m
  out <- rep(NA_integer_, nrow(m))
  valid <- which(rowSums(is.finite(m)) == 3 & rowSums(m^2) > 0)
  starts <- if (length(valid)) seq(1, length(valid), by = block_size) else integer(0)
  for (s in starts) {
    idx <- valid[s:min(length(valid), s + block_size - 1)]
    proj <- m[idx, , drop = FALSE] %*% t(tri$normals)
    # The ray from the centre leaves the hull through the face whose plane it crosses first
    t_cross <- sweep(1 / proj, 2, tri$offsets, `*`)
    t_cross[proj <= 0] <- Inf
    out[idx] <- max.col(-t_cross, ties.method = "first")
  }
  out
}

#' @rdname sphere_triangulation
#' @export
sphere_histogram <- function(tri, v, density = FALSE) {
  idx <- sphere_face_index(tri, v)
  counts <- tabulate(idx[!is.na(idx)], nbins = tri$n_faces)
  if (!density) return(counts)
  total <- sum(counts)
  if (total == 0) return(numeric(tri$n_faces))
  counts / (tri$face_areas * total)
}
