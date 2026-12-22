# Plots of 3D directions: sphere maps and 3D views ----
#
# Same functions as the Python module imu_analysis.sphere_plotting. Sphere maps
# use base graphics; 3D views use base graphics (persp(), static) or rgl
# (interactive, if installed): see new_plot_3d().
# Adapted from angle_visualization (https://github.com/rfayat/angle_visualization),
# Copyright (c) 2021 Romain Fayat, MIT License, and from DISSeCT
# (https://github.com/rfayat/DISSeCT), Copyright (c) 2023 Romain Fayat, MIT
# License: see inst/THIRD_PARTY_LICENSES.md.

.RGB <- c("#D55E00", "#009E73", "#0072B2")  # x, y, z (same colors as plot_imu_dg)
.MAP_RADIUS <- 2  # radius of the map disc (south pole)
.sphere_env <- new.env(parent = emptyenv())  # grid settings of the last map, current 3D scene


# Helpers ----

# Colors for values, from a palette (vector of colors), over zlim
.value_colors <- function(values, palette, zlim) {
  pal <- grDevices::colorRampPalette(palette)(256)
  span <- if (diff(zlim) > 0) diff(zlim) else 1
  i <- floor((values - zlim[1]) / span * 255) + 1
  i <- pmin(256, pmax(1, i))
  out <- pal[i]
  out[is.na(values)] <- NA
  out
}

# Points along the great-circle edges of spherical polygons (array F x nv x 3)
# -> list of matrices (one per face)
.slerp_edges <- function(face_vertices, n_edge) {
  nv <- dim(face_vertices)[2]
  t <- seq(0, 1, length.out = n_edge + 1)[-(n_edge + 1)]
  lapply(seq_len(dim(face_vertices)[1]), function(f) {
    V <- matrix(face_vertices[f, , ], nrow = nv)
    pts <- do.call(rbind, lapply(seq_len(nv), function(j) {
      a <- V[j, ]
      b <- V[j %% nv + 1, ]
      p <- outer(1 - t, a) + outer(t, b)
      p / sqrt(rowSums(p^2))
    }))
    pts
  })
}

# Whether each convex spherical polygon contains -z (either vertex order)
.contains_south_pole <- function(face_vertices) {
  nv <- dim(face_vertices)[2]
  vapply(seq_len(dim(face_vertices)[1]), function(f) {
    V <- matrix(face_vertices[f, , ], nrow = nv)
    side <- vapply(seq_len(nv), function(j) {
      a <- V[j, ]
      b <- V[j %% nv + 1, ]
      -(a[1] * b[2] - a[2] * b[1])  # (a x b) . (0, 0, -1)
    }, numeric(1))
    (all(side >= 0) || all(side <= 0)) && sum(V[, 3]) < 0
  }, logical(1))
}

# Matrix rows separated by NA rows (for vectorized lines() / polygon())
.na_join <- function(mats) {
  do.call(rbind, lapply(mats, function(m) rbind(m, NA)))
}


# Sphere maps ----

.sphere_map_window <- function(colorbar_space = FALSE) {
  lim <- 1.08 * .MAP_RADIUS
  graphics::plot.new()
  graphics::plot.window(xlim = c(-lim, lim + if (colorbar_space) 1.2 else 0),
                        ylim = c(-lim, lim), asp = 1)
}

.sphere_map_grid <- function(parallels, meridians, labels, grid_col, grid_lwd, outline_col) {
  circle <- seq(0, 2 * pi, length.out = 361)
  for (lat in parallels) {
    rho <- 2 * sin((45 - lat / 2) * pi / 180)
    graphics::lines(rho * cos(circle), rho * sin(circle), col = grid_col, lwd = grid_lwd)
  }
  for (lon in meridians) {
    xy <- laea_project(latitude_longitude_to_cartesian(c(90, -90), c(lon, lon), degrees = TRUE))
    graphics::lines(xy[, 1], xy[, 2], col = grid_col, lwd = grid_lwd)
  }
  graphics::lines(.MAP_RADIUS * cos(circle), .MAP_RADIUS * sin(circle), col = outline_col, lwd = 1.5 * grid_lwd)
  if (labels) {
    # On the equator, where the axes cross it; light box: readable over a histogram
    pos <- rbind(laea_project(rbind(c(1, 0, 0), c(0, 1, 0), c(-1, 0, 0), c(0, -1, 0))), c(0, 0))
    lab <- c("+x", "+y", "-x", "-y", "+z")
    w <- graphics::strwidth(lab, cex = 0.8) / 2 + 0.03
    h <- graphics::strheight(lab, cex = 0.8) / 2 + 0.03
    graphics::rect(pos[, 1] - w, pos[, 2] - h, pos[, 1] + w, pos[, 2] + h,
                   col = grDevices::adjustcolor("white", 0.7), border = NA)
    graphics::text(pos[, 1], pos[, 2], lab, cex = 0.8, col = "grey25")
  }
}

#' Sphere Map: Equal-Area Map of the Unit Sphere
#'
#' Starts a new plot showing the unit sphere seen from above +z, flattened
#' with the Lambert azimuthal equal-area projection (\code{laea_project()}):
#' +z at the centre, the equator (xy plane) on the circle of radius
#' \eqn{\sqrt{2}}, and -z on the outer circle (radius 2). Directions plotted
#' with \code{plot_sphere_map()}, \code{scatter_sphere_map()},
#' \code{plot_sphere_map_gradient()} or \code{plot_spherical_histogram()} then
#' appear at their place on the sphere.
#'
#' Same as \code{sphere_map()} in the Python package \code{imu_analysis}.
#' Small margins suit it, e.g. \code{par(mar = c(1, 1, 2, 1))}.
#'
#' @param parallels Latitudes of the circles to draw, in degrees (90 = +z,
#'   0 = equator, -90 = -z).
#' @param meridians Longitudes of the radial lines to draw, in degrees
#'   (0 = +x, 90 = +y).
#' @param labels Logical: label the axis directions (+x, +y, -x, -y, +z).
#' @param grid_col,grid_lwd Color and width of the grid lines.
#' @param outline_col Color of the outline (-z).
#' @param colorbar_space Logical: leave room on the right for a colorbar.
#' @param main Title.
#'
#' @return Invisibly \code{NULL}.
#'
#' @examples
#' set.seed(1)
#' v <- cbind(cumsum(rnorm(200, 0, 0.02)), cumsum(rnorm(200, 0, 0.02)), 1)
#' sphere_map(main = "A path near +z")
#' plot_sphere_map(v, col = "purple", lwd = 2)
#'
#' @seealso \code{plot_sphere_map()}, \code{plot_spherical_histogram()}
#' @export
sphere_map <- function(parallels = c(45, 0, -45), meridians = c(0, 90, 180, 270),
                       labels = TRUE, grid_col = "grey60", grid_lwd = 0.8,
                       outline_col = "grey30", colorbar_space = FALSE, main = NULL) {
  .sphere_map_window(colorbar_space)
  grid <- list(parallels = parallels, meridians = meridians, labels = labels,
               grid_col = grid_col, grid_lwd = grid_lwd, outline_col = outline_col)
  assign("grid", grid, envir = .sphere_env)
  do.call(.sphere_map_grid, grid)
  if (!is.null(main)) graphics::title(main = main)
  invisible(NULL)
}

#' Plot Directions on a Sphere Map
#'
#' Draw directions on a sphere map started with \code{sphere_map()}: a path
#' (\code{plot_sphere_map()}), points (\code{scatter_sphere_map()}), a path
#' colored from start to end (\code{plot_sphere_map_gradient()}), or filled
#' spherical polygons (\code{fill_sphere_map_faces()}).
#'
#' A path passing close to -z jumps across the map (-z is the whole outline):
#' the line is broken where consecutive points are more than \code{max_jump}
#' apart on the map (the disc has radius 2). A polygon containing -z cannot
#' be drawn and is left out.
#'
#' Same as the functions of the same names in the Python package
#' \code{imu_analysis}; they replace \code{plot_projected_euclidean()},
#' \code{scatter_projected_euclidean()} and
#' \code{fill_projected_faces_euclidean()} of angle_visualization and
#' \code{plot_projected_euclidean_gradient()} of DISSeCT.
#'
#' @param v Directions (their norm is ignored): matrix with 3 columns, e.g.
#'   the gravitational acceleration \code{ax_G, ay_G, az_G}.
#' @param max_jump Numeric, or \code{NULL} to never break the line.
#' @param palette Colors along the path, from first to last segment
#'   (interpolated), e.g. \code{c("#B878FF", "#4A3066")}.
#' @param face_vertices Array (faces x vertices x 3) of the vertices of each
#'   spherical polygon, in order, e.g. \code{sphere_triangulation()$face_vertices}.
#' @param col Fill color(s), one or one per face.
#' @param border Border color(s); default: the fill colors.
#' @param n_edge Points per edge: the edges are great-circle arcs, curved on
#'   the map.
#' @param ... Graphical parameters passed to \code{lines()},
#'   \code{points()}, \code{segments()} or \code{polygon()} (e.g.
#'   \code{col}, \code{lwd}, \code{pch}).
#'
#' @return Invisibly, the map coordinates.
#'
#' @examples
#' set.seed(1)
#' v <- cbind(cumsum(rnorm(300, 0, 0.03)), cumsum(rnorm(300, 0, 0.03)), 1)
#' sphere_map()
#' plot_sphere_map_gradient(v, palette = c("#B878FF", "#4A3066"), lwd = 2)
#' scatter_sphere_map(v[c(1, 300), ], pch = 19)
#'
#' @seealso \code{sphere_map()}, \code{laea_project()}
#' @name plot_sphere_map
NULL

#' @rdname plot_sphere_map
#' @export
plot_sphere_map <- function(v, max_jump = 1, ...) {
  xy <- laea_project(.as_vectors(v)$m)
  if (!is.null(max_jump) && nrow(xy) > 1) {
    jump <- which(sqrt(rowSums(diff(xy)^2)) > max_jump)
    if (length(jump)) {
      pieces <- split(seq_len(nrow(xy)), findInterval(seq_len(nrow(xy)), jump + 1))
      xy <- .na_join(lapply(pieces, function(i) xy[i, , drop = FALSE]))
    }
  }
  graphics::lines(xy[, 1], xy[, 2], ...)
  invisible(xy)
}

#' @rdname plot_sphere_map
#' @export
scatter_sphere_map <- function(v, ...) {
  xy <- laea_project(.as_vectors(v)$m)
  graphics::points(xy[, 1], xy[, 2], ...)
  invisible(xy)
}

#' @rdname plot_sphere_map
#' @export
plot_sphere_map_gradient <- function(v, palette = grDevices::hcl.colors(256, "viridis"),
                                     max_jump = 1, ...) {
  xy <- laea_project(.as_vectors(v)$m)
  n <- nrow(xy) - 1
  if (n < 1) return(invisible(xy))
  cols <- grDevices::colorRampPalette(palette)(n)
  keep <- rep(TRUE, n)
  if (!is.null(max_jump)) keep <- sqrt(rowSums(diff(xy)^2)) <= max_jump
  graphics::segments(xy[-(n + 1), 1][keep], xy[-(n + 1), 2][keep], xy[-1, 1][keep], xy[-1, 2][keep],
                     col = cols[keep], ...)
  invisible(xy)
}

#' @rdname plot_sphere_map
#' @export
fill_sphere_map_faces <- function(face_vertices, col = "grey", border = col, n_edge = 8, ...) {
  fv <- face_vertices
  if (length(dim(fv)) != 3 || dim(fv)[3] != 3) {
    stop("`face_vertices` must be an array (faces x vertices x 3).", call. = FALSE)
  }
  n <- dim(fv)[1]
  col <- rep_len(col, n)
  border <- rep_len(border, n)
  keep <- !.contains_south_pole(fv)
  polygons <- lapply(.slerp_edges(fv[keep, , , drop = FALSE], n_edge), laea_project)
  xy <- .na_join(polygons)
  graphics::polygon(xy[, 1], xy[, 2], col = col[keep], border = border[keep], ...)
  invisible(polygons)
}


# 3D scenes ----

.require_rgl <- function() {
  if (!requireNamespace("rgl", quietly = TRUE)) {
    stop('engine = "rgl" needs the rgl package: install.packages("rgl"), or use engine = "base".',
         call. = FALSE)
  }
}

#' Start a 3D Plot (Base Graphics or rgl)
#'
#' Opens a 3D scene for \code{plot_sphere_3d()}, \code{plot_xyz_3d()},
#' \code{plot_arrow_3d()}, \code{plot_faces_3d()}, \code{plot_gradient()},
#' \code{plot_quaternion_3d()} and \code{plot_spherical_histogram(kind =
#' "3d")}, which then draw on it. With \code{engine = "base"} (default), the
#' scene is a static plot drawn with \code{persp()} (works everywhere,
#' including R Markdown); with \code{engine = "rgl"}, an interactive rgl
#' window (needs the rgl package). The plotting functions use the engine of
#' the current scene, and open a base scene if there is none.
#'
#' @param engine \code{"base"} or \code{"rgl"}.
#' @param theta,phi Viewing angles in degrees: azimuth and elevation (as in
#'   \code{persp()} and \code{rgl::view3d()}).
#' @param lim Range of the three axes (equal scales).
#' @param main Title.
#' @param ... Passed to \code{persp()} (base engine), e.g. \code{r} (distance
#'   of the eye: larger values reduce the perspective).
#'
#' @return Invisibly, for \code{engine = "base"}, the viewing
#'   transformation matrix of \code{persp()} (for \code{trans3d()}).
#'
#' @examples
#' new_plot_3d(theta = 30, phi = 20)
#' plot_sphere_3d(col = "grey", alpha = 0.15)
#' plot_xyz_3d(arrows = TRUE)
#' \dontrun{
#' new_plot_3d(engine = "rgl")  # interactive, needs rgl
#' plot_sphere_3d(col = "grey", alpha = 0.15)
#' plot_xyz_3d(arrows = TRUE)
#' }
#'
#' @seealso \code{plot_sphere_3d()}
#' @export
new_plot_3d <- function(engine = c("base", "rgl"), theta = 30, phi = 20, lim = c(-1.25, 1.25), main = NULL, ...) {
  engine <- match.arg(engine)
  pmat <- NULL
  if (engine == "base") {
    pmat <- graphics::persp(lim, lim, matrix(lim[1], 2, 2), zlim = lim, theta = theta, phi = phi,
                            scale = FALSE, box = FALSE, border = NA, col = NA, main = main, ...)
    # persp() places the scene off-centre: centre the window on the origin
    corners <- as.matrix(expand.grid(lim, lim, lim))
    a <- max(abs(.proj(corners, pmat))) * 0.85
    graphics::plot.window(xlim = c(-a, a), ylim = c(-a, a), asp = 1)
  } else {
    .require_rgl()
    rgl::open3d()
    rgl::view3d(theta = theta, phi = phi)
    rgl::aspect3d(1, 1, 1)
    if (!is.null(main)) rgl::title3d(main = main)
  }
  assign("scene", list(engine = engine, pmat = pmat), envir = .sphere_env)
  invisible(pmat)
}

# Current scene, opened with engine (or base) if there is none or another engine is asked
.scene <- function(engine = NULL) {
  scene <- if (exists("scene", envir = .sphere_env)) get("scene", envir = .sphere_env) else NULL
  if (is.null(scene) || (!is.null(engine) && engine != scene$engine) ||
      (scene$engine == "base" && grDevices::dev.cur() == 1)) {
    new_plot_3d(engine = if (is.null(engine)) "base" else engine)
    scene <- get("scene", envir = .sphere_env)
  }
  scene
}

.proj <- function(m, pmat) {
  p <- grDevices::trans3d(m[, 1], m[, 2], m[, 3], pmat)
  cbind(p$x, p$y)
}

.depth <- function(m, pmat) {
  h <- cbind(m, 1) %*% pmat
  h[, 3] / h[, 4]  # larger = closer to the viewer
}


# 3D helpers ----

#' 3D Plots: Sphere, Axes, Arrows, Faces, Paths and Quaternions
#'
#' Draw on the current 3D scene (see \code{new_plot_3d()}): a sphere
#' (\code{plot_sphere_3d()}), the x, y, z axes or the columns of a matrix
#' (\code{plot_xyz_3d()}), an arrow (\code{plot_arrow_3d()}), polygons
#' (\code{plot_faces_3d()}), a 2D or 3D path colored from start to end
#' (\code{plot_gradient()}; 2D paths are drawn on the current 2D plot), or a
#' quaternion (\code{plot_quaternion_3d()}: a pure quaternion, \code{w = 0},
#' as the arrow \code{(x, y, z)}; a unit quaternion, i.e. a rotation, as an
#' arrow along its rotation axis, of length \code{2 * radius}, through a
#' translucent sphere).
#'
#' With the base engine, a sphere is drawn as its filled outline, and faces
#' are drawn from back to front (opaque surfaces look right); lines and
#' arrows are drawn on top, hidden parts included.
#'
#' Same as the functions of the same names in the Python package
#' \code{imu_analysis} (adapted from angle_visualization and DISSeCT).
#'
#' @param radius,origin Radius and centre of the sphere.
#' @param col,alpha Color and opacity.
#' @param wire Logical: also draw meridians and parallels (base engine).
#' @param steps Resolution of the sphere.
#' @param length Length of the axes drawn.
#' @param colors Colors of x, y, z (default: those of \code{plot_imu_dg()}).
#' @param arrows Logical: arrows instead of lines.
#' @param V Optional 3 x 3 matrix whose columns are drawn instead of the axes
#'   (e.g. a rotation matrix: the axes of a rotated frame).
#' @param vector Arrow, from \code{origin} to \code{origin + vector}.
#' @param face_vertices Array (faces x vertices x 3), e.g.
#'   \code{sphere_triangulation()$face_vertices}.
#' @param border Border colors (base engine; \code{NA} for none).
#' @param X Path: matrix with 2 or 3 columns.
#' @param palette Colors along the path (interpolated).
#' @param q Quaternion \code{(w, x, y, z)}.
#' @param tol Tolerance for \code{w == 0} and for a unit norm.
#' @param lwd Line width.
#' @param engine \code{"base"} or \code{"rgl"}; default: the engine of the
#'   current scene (see \code{new_plot_3d()}).
#' @param ... Graphical parameters passed to the drawing functions.
#'
#' @return Invisibly \code{NULL}; \code{plot_quaternion_3d()} returns the
#'   rotation angle (rad) for a rotation.
#'
#' @examples
#' new_plot_3d(theta = 30, phi = 20)
#' plot_sphere_3d(col = "grey", alpha = 0.15)
#' plot_xyz_3d()
#' set.seed(1)
#' path <- cbind(cumsum(rnorm(100, 0, 0.02)), cumsum(rnorm(100, 0, 0.02)), 1)
#' plot_gradient(path / sqrt(rowSums(path^2)), palette = c("#B878FF", "#4A3066"))
#'
#' new_plot_3d()
#' plot_quaternion_3d(c(cos(pi / 12), sin(pi / 12) * c(1, 0.25, 0.75) / sqrt(1.625)))
#'
#' @seealso \code{new_plot_3d()}, \code{plot_spherical_histogram()}
#' @name plot_3d
NULL

#' @rdname plot_3d
#' @export
plot_sphere_3d <- function(radius = 1, origin = c(0, 0, 0), col = "grey", alpha = 0.15,
                           wire = FALSE, steps = 24, engine = NULL, ...) {
  scene <- .scene(engine)
  if (scene$engine == "rgl") {
    rgl::spheres3d(origin[1], origin[2], origin[3], radius = radius, color = col, alpha = alpha, ...)
    return(invisible(NULL))
  }
  u <- seq(0, 2 * pi, length.out = 2 * steps + 1)
  w <- seq(0, pi, length.out = steps + 1)
  grid <- expand.grid(u = u, w = w)
  pts <- cbind(radius * cos(grid$u) * sin(grid$w) + origin[1],
               radius * sin(grid$u) * sin(grid$w) + origin[2],
               radius * cos(grid$w) + origin[3])
  xy <- .proj(pts, scene$pmat)
  hull <- grDevices::chull(xy)
  graphics::polygon(xy[hull, 1], xy[hull, 2], col = grDevices::adjustcolor(col, alpha), border = NA, ...)
  if (wire) {
    for (lat in seq(-60, 60, by = 30)) {
      p <- latitude_longitude_to_cartesian(rep(lat, 73), seq(0, 360, by = 5), degrees = TRUE)
      graphics::lines(.proj(radius * p + rep(origin, each = 73), scene$pmat), col = col, lwd = 0.5)
    }
    for (lon in seq(0, 330, by = 30)) {
      p <- latitude_longitude_to_cartesian(seq(-90, 90, by = 5), rep(lon, 37), degrees = TRUE)
      graphics::lines(.proj(radius * p + rep(origin, each = 37), scene$pmat), col = col, lwd = 0.5)
    }
  }
  invisible(NULL)
}

#' @rdname plot_3d
#' @export
plot_arrow_3d <- function(vector, origin = c(0, 0, 0), col = "black", lwd = 2, engine = NULL, ...) {
  scene <- .scene(engine)
  p0 <- as.numeric(origin)
  p1 <- p0 + as.numeric(vector)
  if (scene$engine == "rgl") {
    rgl::arrow3d(p0, p1, type = "rotation", col = col, ...)
  } else {
    xy <- .proj(rbind(p0, p1), scene$pmat)
    graphics::arrows(xy[1, 1], xy[1, 2], xy[2, 1], xy[2, 2], length = 0.08, col = col, lwd = lwd, ...)
  }
  invisible(NULL)
}

#' @rdname plot_3d
#' @export
plot_xyz_3d <- function(length = 1, origin = c(0, 0, 0), colors = .RGB, arrows = FALSE,
                        V = NULL, lwd = 2, engine = NULL, ...) {
  scene <- .scene(engine)
  V <- if (is.null(V)) length * diag(3) else as.matrix(V)
  origin <- as.numeric(origin)
  for (j in 1:3) {
    if (arrows) {
      plot_arrow_3d(V[, j], origin = origin, col = colors[j], lwd = lwd, engine = scene$engine, ...)
    } else if (scene$engine == "rgl") {
      rgl::segments3d(rbind(origin, origin + V[, j]), col = colors[j], lwd = lwd, ...)
    } else {
      xy <- .proj(rbind(origin, origin + V[, j]), scene$pmat)
      graphics::lines(xy, col = colors[j], lwd = lwd, ...)
    }
  }
  invisible(NULL)
}

#' @rdname plot_3d
#' @export
plot_faces_3d <- function(face_vertices, col = "grey", border = NA, engine = NULL, ...) {
  scene <- .scene(engine)
  fv <- face_vertices
  n <- dim(fv)[1]
  nv <- dim(fv)[2]
  col <- rep_len(col, n)
  if (scene$engine == "rgl") {
    if (nv == 3) {
      xyz <- do.call(rbind, lapply(seq_len(n), function(f) matrix(fv[f, , ], nrow = 3)))
      rgl::triangles3d(xyz, color = rep(col, each = 3), ...)
    } else {
      for (f in seq_len(n)) rgl::polygon3d(matrix(fv[f, , ], nrow = nv), col = col[f], ...)
    }
    return(invisible(NULL))
  }
  border <- rep_len(border, n)
  centroids <- apply(fv, c(1, 3), mean)
  ord <- order(.depth(matrix(centroids, ncol = 3), scene$pmat))  # back to front
  polygons <- lapply(ord, function(f) .proj(matrix(fv[f, , ], nrow = nv), scene$pmat))
  xy <- .na_join(polygons)
  graphics::polygon(xy[, 1], xy[, 2], col = col[ord], border = border[ord], ...)
  invisible(NULL)
}

#' @rdname plot_3d
#' @export
plot_gradient <- function(X, palette = grDevices::hcl.colors(256, "viridis"), lwd = 2, engine = NULL, ...) {
  X <- as.matrix(X)
  n <- nrow(X) - 1
  if (n < 1) return(invisible(NULL))
  cols <- grDevices::colorRampPalette(palette)(n)
  if (ncol(X) == 2) {
    graphics::segments(X[-(n + 1), 1], X[-(n + 1), 2], X[-1, 1], X[-1, 2], col = cols, lwd = lwd, ...)
    return(invisible(NULL))
  }
  if (ncol(X) != 3) stop("`X` must have 2 or 3 columns.", call. = FALSE)
  scene <- .scene(engine)
  if (scene$engine == "rgl") {
    seg <- matrix(t(cbind(X[-(n + 1), ], X[-1, ])), ncol = 3, byrow = TRUE)
    rgl::segments3d(seg, col = rep(cols, each = 2), lwd = lwd, ...)
  } else {
    xy <- .proj(X, scene$pmat)
    graphics::segments(xy[-(n + 1), 1], xy[-(n + 1), 2], xy[-1, 1], xy[-1, 2], col = cols, lwd = lwd, ...)
  }
  invisible(NULL)
}

#' @rdname plot_3d
#' @export
plot_quaternion_3d <- function(q, radius = 1, origin = c(0, 0, 0), tol = 1e-7, engine = NULL) {
  scene <- .scene(engine)
  q <- as.numeric(q)
  w <- q[1]
  vec <- q[2:4]
  if (abs(w) < tol) {
    plot_arrow_3d(vec, origin = origin, col = "black", lwd = 3, engine = scene$engine)
    return(invisible(NULL))
  }
  if (abs(sqrt(sum(q^2)) - 1) >= tol) {
    stop("Expected a quaternion representing a vector (w = 0) or a rotation (unit norm).", call. = FALSE)
  }
  axis <- 2 * radius * vec / sqrt(sum(vec^2))
  plot_sphere_3d(radius = radius, origin = origin, col = "grey", alpha = 0.5, engine = scene$engine)
  plot_arrow_3d(axis, origin = as.numeric(origin) - axis / 2, col = "black", lwd = 3, engine = scene$engine)
  invisible(2 * atan2(sqrt(sum(vec^2)), w))
}


# Spherical histogram ----

.colorbar <- function(zlim, palette, x0 = 2.45, x1 = 2.65, y0 = -1.6, y1 = 1.6) {
  pal <- grDevices::colorRampPalette(palette)(100)
  y <- seq(y0, y1, length.out = 101)
  graphics::rect(x0, y[-101], x1, y[-1], col = pal, border = NA)
  graphics::rect(x0, y0, x1, y1, border = "grey30")
  ticks <- pretty(zlim, n = 5)
  ticks <- ticks[ticks >= zlim[1] & ticks <= zlim[2]]
  yt <- y0 + (ticks - zlim[1]) / (if (diff(zlim) > 0) diff(zlim) else 1) * (y1 - y0)
  graphics::segments(x1, yt, x1 + 0.06, yt, col = "grey30")
  graphics::text(x1 + 0.1, yt, format(ticks), adj = 0, cex = 0.75)
}

#' Draw a Spherical Histogram
#'
#' One color per face of a triangulated sphere: on a sphere map
#' (\code{kind = "map"}, equal-area, so colors are comparable across the map;
#' the face containing -z cannot be drawn and is left out) or in 3D
#' (\code{kind = "3d"}).
#'
#' Same as \code{plot_spherical_histogram()} in the Python package
#' \code{imu_analysis}.
#'
#' @param tri A \code{sphere_triangulation} object.
#' @param values One value per face, e.g. \code{sphere_histogram(tri, gravity,
#'   density = TRUE)}.
#' @param kind \code{"map"} or \code{"3d"}.
#' @param palette Colors (interpolated) from low to high values.
#' @param zlim Range of values mapped to the palette (default: range of
#'   \code{values}).
#' @param colorbar Logical: draw a colorbar (map only).
#' @param add Logical: draw on the current map or 3D scene instead of
#'   starting a new one.
#' @param engine 3D engine (\code{"base"} or \code{"rgl"}), see
#'   \code{new_plot_3d()}.
#' @param main Title.
#' @param ... Passed to \code{sphere_map()} (map) or \code{new_plot_3d()}
#'   (3D) when \code{add = FALSE}.
#'
#' @return Invisibly, the color of each face.
#'
#' @examples
#' tri <- sphere_triangulation(300)
#' set.seed(1)
#' v <- cbind(rnorm(5000, 0, 0.3), rnorm(5000, 0, 0.15), 1)
#' plot_spherical_histogram(tri, sphere_histogram(tri, v, density = TRUE),
#'                          main = "Density (1/sr)")
#'
#' @seealso \code{sphere_triangulation()}, \code{sphere_map()}
#' @export
plot_spherical_histogram <- function(tri, values, kind = c("map", "3d"),
                                     palette = grDevices::hcl.colors(100, "viridis"),
                                     zlim = NULL, colorbar = TRUE, add = FALSE,
                                     engine = NULL, main = NULL, ...) {
  kind <- match.arg(kind)
  if (!inherits(tri, "sphere_triangulation")) stop("`tri` must come from sphere_triangulation().", call. = FALSE)
  values <- as.numeric(values)
  if (length(values) != tri$n_faces) {
    stop(sprintf("`values` must have one value per face (%d), got %d.", tri$n_faces, length(values)), call. = FALSE)
  }
  if (is.null(zlim)) zlim <- range(values, na.rm = TRUE)
  cols <- .value_colors(values, palette, zlim)
  if (kind == "map") {
    if (!add) {
      .sphere_map_window(colorbar_space = colorbar)
      if (!is.null(main)) graphics::title(main = main)
    }
    fill_sphere_map_faces(tri$face_vertices, col = cols, border = cols)
    # grid on top of the faces
    grid <- if (exists("grid", envir = .sphere_env)) get("grid", envir = .sphere_env) else NULL
    if (!add || is.null(grid)) {
      grid <- utils::modifyList(list(parallels = c(45, 0, -45), meridians = c(0, 90, 180, 270), labels = TRUE,
                                     grid_col = "grey60", grid_lwd = 0.8, outline_col = "grey30"),
                                list(...))
      assign("grid", grid, envir = .sphere_env)
    }
    do.call(.sphere_map_grid, grid)
    if (colorbar) .colorbar(zlim, palette)
  } else {
    if (!add) new_plot_3d(engine = if (is.null(engine)) "base" else engine, main = main, ...)
    plot_faces_3d(tri$face_vertices, col = cols, border = cols, engine = engine)
  }
  invisible(cols)
}
