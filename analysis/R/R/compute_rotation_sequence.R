# Rotation matrices ----

# Construct a 3x3 right-handed pitch rotation matrix R_y(theta) about the +Y axis.
# Note: matrix() in R fills column-by-column by default, so the 3 columns are:
# col 1 = (cos(theta), 0, sin(theta))^T, col 2 = (0, 1, 0)^T, col 3 = (-sin(theta), 0, cos(theta))^T.
rot_y <- function(theta) {
  matrix(c(
    cos(theta), 0, -sin(theta),
    0,          1,  0,
    sin(theta), 0,  cos(theta)
  ), nrow = 3, ncol = 3)
}

# Construct a 3x3 right-handed roll rotation matrix R_x(phi) about the +X axis.
# Filled column-by-column: col 1 = (1, 0, 0)^T, col 2 = (0, cos(phi), -sin(phi))^T,
# col 3 = (0, sin(phi), cos(phi))^T.
rot_x <- function(phi) {
  matrix(c(
    1,  0,        0,
    0,  cos(phi), sin(phi),
    0, -sin(phi), cos(phi)
  ), nrow = 3, ncol = 3)
}


# Inverse angle calculation ----

# Validate a 3D target vector `p`, reject near-zero vectors below `tol`,
# and return its unit-length vector on the unit sphere.
format_p <- function(p, tol=1e-12) {
  
  # Coerce `target` to a plain numeric vector so matrix/arithmetic ops behave consistently
  p <- as.numeric(p)
  
  # Reject non-3D inputs or missing values early before computing norms
  if (length(p) != 3 || any(is.na(p))) {
    stop("`p` must be a numeric vector of length 3.")
  }
  
  # Compute Euclidean length of `target` to normalize onto the unit sphere
  norm_p <- sqrt(sum(p^2))
  
  # Guard against division by zero if a zero or near-zero vector is supplied
  if (norm_p < tol) {
    stop("`target` cannot be the zero vector.")
  }
  
  # Unit destination vector `p` = (x, y, z)^T on the unit sphere
  p <- p / norm_p
  
  return(p) 
}

# Compute pitch (theta about +Y) and roll (phi about +X) angles in radians
# for a normalized 3D target vector `p`, setting `phi = 0` near the +/-X poles.
#' @export
angles_from_target <- function(p, tol = 1e-12) {
  
  p <- format_p(p)
  
  # Clamp p[1] (the x-coordinate) to [-1, 1] to prevent NaN from floating-point rounding in asin()
  x <- max(-1, min(1, p[1]))
  
  # Solve for pitch angle theta in [-pi/2, pi/2] from x = sin(theta)
  theta <- asin(x)
  
  # Solve for roll angle phi in [-pi, pi] from y = -cos(theta)*sin(phi) and z = cos(theta)*cos(phi).
  # At the +/-X poles (|x| ~ 1, cos(theta) ~ 0), roll around X leaves the point unchanged, so phi = 0.
  phi <- if (abs(abs(x) - 1) < tol) 0 else atan2(-p[2], p[3])
  
  c(theta = theta, phi = phi)
}


# Target poses distribution ----

# Generate N approximately evenly-distributed points on the unit sphere
# using a Fibonacci spiral lattice
#' @export
fibonacci_sphere <- function(n) {
  if (!is.numeric(n) || length(n) != 1 || n < 1) {
    stop("`n` must be a positive integer.")
  }
  n <- as.integer(n)
  if (n == 1L) {
    return(matrix(c(0, 0, 1), nrow = 1, ncol = 3,
                  dimnames = list("pose_1", c("x", "y", "z"))))
  }
  
  golden_angle <- pi * (3 - sqrt(5))
  idx <- seq.int(0L, n - 1L)
  
  z <- 1 - 2 * idx / (n - 1)
  radius_xy <- sqrt(pmax(0, 1 - z^2))
  azim <- golden_angle * idx
  
  x <- radius_xy * cos(azim)
  y <- radius_xy * sin(azim)
  
  pts <- cbind(x = x, y = y, z = z)
  rownames(pts) <- paste0("pose_", seq_len(n))
  pts
}


# Pitch-roll angle series ----

# Generate an N x 7 matrix of target sphere coordinates and pitch-roll angles
# for N evenly distributed poses on the unit sphere.
# Columns: x, y, z (target unit vector), theta_rad, phi_rad (radians),
#          theta_deg, phi_deg (degrees).
#' @export
generate_pitch_roll_poses <- function(n, tol = 1e-12) {
  targets <- fibonacci_sphere(n)
  
  angles <- t(apply(targets, 1L, angles_from_target, tol = tol))
  colnames(angles) <- c("theta_rad", "phi_rad")
  
  angles_deg <- angles * (180 / pi)
  colnames(angles_deg) <- c("theta_deg", "phi_deg")
  
  out <- cbind(targets, angles, angles_deg)
  rownames(out) <- rownames(targets)
  out
}


# Rgl plotting ----

# Construct a 4x4 camera view matrix looking from `pos` toward the origin (0, 0, 0)
# using `up_vec` as the world up reference to orient screen right, up, and out axes.
view_matrix_from_pos <- function(pos, up_vec = c(0, 0, 1)) {
  pos <- as.numeric(pos)
  out_dir <- pos / sqrt(sum(pos^2))       # Points from origin (0,0,0) toward viewer
  fwd_dir <- -out_dir                     # Points from viewer toward origin (0,0,0)
  
  # Screen right = fwd_dir x up_vec
  right_raw <- c(
    fwd_dir[2] * up_vec[3] - fwd_dir[3] * up_vec[2],
    fwd_dir[3] * up_vec[1] - fwd_dir[1] * up_vec[3],
    fwd_dir[1] * up_vec[2] - fwd_dir[2] * up_vec[1]
  )
  right_dir <- right_raw / sqrt(sum(right_raw^2))
  
  # Screen up = right_dir x fwd_dir (+Z stays upward)
  up_dir <- c(
    right_dir[2] * fwd_dir[3] - right_dir[3] * fwd_dir[2],
    right_dir[3] * fwd_dir[1] - right_dir[1] * fwd_dir[3],
    right_dir[1] * fwd_dir[2] - right_dir[2] * fwd_dir[1]
  )
  
  m <- diag(4)
  m[1, 1:3] <- right_dir
  m[2, 1:3] <- up_dir
  m[3, 1:3] <- out_dir
  m
}

# Compute pitch (theta) and roll (phi) angles on the unit sphere from v0 = (0, 0, 1)
# to a normalized target vector `target`, and optionally visualize the two-step
# rotation arcs in 3D using `rgl`.
#
# Parameters:
#   target      - Numeric vector of length 3 specifying the destination direction.
#   plot        - Logical; whether to render the 3D `rgl` scene (default TRUE).
#   n_steps     - Number of interpolation points sampled along each rotation arc.
#   show_axes   - Logical; whether to draw +/-X, +/-Y, +/-Z reference axes and labels.
#   clear_scene - Logical; whether to open a fresh `rgl` device with a white background.
#   view_pos    - Numeric vector of length 3 defining the camera viewpoint direction
#                 (defaults to c(-0.5, -0.5, 0.5)) passed to `view_matrix_from_pos()`.
#' @export
plot_pitch_roll_sequence <- function(target,
                                     tol=1e-12,
                                     plot = TRUE,
                                     n_steps = 100,
                                     clear_scene = TRUE,
                                     view_pos = c(-0.5, -0.5, 0.5)) {
  
  p <- format_p(target, tol)
  
  angles <- angles_from_target(target, tol)
  theta <- as.numeric(angles['theta'])
  phi <- as.numeric(angles['phi'])
  
  # Initial reference unit vector at zero rotation (theta = 0, phi = 0)
  v0 <- c(0, 0, 1)
  
  # Intermediate point v1 on the unit sphere after applying first rotation R_y(theta) to v0
  v1 <- as.numeric(rot_y(theta) %*% v0)
  
  if (isTRUE(plot)) {
    # Generate `n_steps` evenly spaced pitch angles from 0 to `theta`
    theta_seq <- seq(0, theta, length.out = n_steps)
    
    # Evaluate v0 rotated by each intermediate pitch angle to trace the pitch arc in the XZ plane
    pitch_arc <- t(vapply(theta_seq, function(th) as.numeric(rot_y(th) %*% v0), numeric(3)))
    
    # Generate `n_steps` evenly spaced roll angles from 0 to `phi`
    phi_seq <- seq(0, phi, length.out = n_steps)
    
    # Evaluate v1 rotated by each intermediate roll angle to trace the roll arc at constant x = sin(theta)
    roll_arc <- t(vapply(phi_seq, function(ph) as.numeric(rot_x(ph) %*% v1), numeric(3)))
    
    # Open a new `rgl` graphics window with a clean white background when requested
    if (clear_scene) {
      rgl::open3d()
      rgl::bg3d("white")
    }
    
    # Draw a semi-transparent unit sphere centered at the origin to provide spatial context
    rgl::spheres3d(0, 0, 0, radius = 1, color = "#D9E2EC", alpha = 0.25, lit = TRUE)
    
    # Overlay a slightly larger wireframe sphere to accentuate curvature and 3D depth
    rgl::spheres3d(0, 0, 0, radius = 1.001, color = "#BCCCDC", front = "lines", back = "lines", alpha = 0.35)
    
    # Draw signed coordinate axes and axis labels outside the unit sphere
    
    # Half-length of each axis line in scene units (extends past unit radius = 1)
    axis_len <- 1.35
    
    # Draw +X / -X axis segment in red
    rgl::segments3d(rbind(c(-axis_len, 0, 0), c(axis_len, 0, 0)), col = "#D64545", lwd = 1.5)
    
    # Draw +Y / -Y axis segment in green
    rgl::segments3d(rbind(c(0, -axis_len, 0), c(0, axis_len, 0)), col = "#2F9E44", lwd = 1.5)
    
    # Draw +Z / -Z axis segment in blue
    rgl::segments3d(rbind(c(0, 0, -axis_len), c(0, 0, axis_len)), col = "#1971C2", lwd = 1.5)
    
    # Place bold axis labels slightly beyond the positive tip of each axis
    rgl::text3d(
      x = c(axis_len + 0.08, 0, 0),
      y = c(0, axis_len + 0.08, 0),
      z = c(0, 0, axis_len + 0.08),
      texts = c("+X", "+Y", "+Z"),
      col = c("#D64545", "#2F9E44", "#1971C2"),
      cex = 1.1, font = 2
    )
    
    # Draw the first rotation trajectory (pitch about Y, v0 -> v1) as a thick orange curve
    rgl::lines3d(pitch_arc, col = "#E67700", lwd = 4)
    
    # Draw the second rotation trajectory (roll about X, v1 -> p) as a thick purple curve
    rgl::lines3d(roll_arc,  col = "#7048E8", lwd = 4)
    
    # Stack the three key waypoints (start, post-pitch intermediate, final target) as rows
    pts <- rbind(v0, v1, p)
    
    # Render spheres marking v0 (blue), v1 (orange), and p (red)
    rgl::spheres3d(pts, radius = 0.032, col = c("#1971C2", "#E67700", "#C92A2A"))
    
    # Place radial offset text annotations for each waypoint, showing angles in degrees
    rgl::text3d(
      pts * 1.12,
      texts = c(
        "Start (0,0,1)",
        sprintf("After Pitch (%.1f°)", theta * 180 / pi),
        sprintf("Target (Roll %.1f°)", phi * 180 / pi)
      ),
      col = c("#1971C2", "#D9480F", "#C92A2A"),
      cex = 0.95, font = 2
    )
    
    # Orient camera from `view_pos` = (0.5, 0.5, 0.5) toward origin with +Z upward
    cam_matrix <- view_matrix_from_pos(view_pos, up_vec = c(0, 0, 1))
    
    # Apply the custom view matrix, field of view (30 deg), and zoom level (0.85)
    rgl::view3d(userMatrix = cam_matrix, fov = 30, zoom = 0.85)
  }
  
  # Return geometric and angular details invisibly for programmatic inspection
  invisible(list(
    target = p,
    intermediate = v1,
    theta_rad = theta,
    phi_rad = phi,
    theta_deg = theta * 180 / pi,
    phi_deg = phi * 180 / pi
  ))
}

# Plot N target points generated by fibonacci_sphere(n) on the unit sphere using rgl.
#' @export
plot_fibonacci_sphere <- function(n,
                                  show_sphere = TRUE,
                                  sphere_alpha = 0.12,
                                  sphere_col = "grey80",
                                  point_col = "firebrick",
                                  point_size = 8,
                                  show_labels = FALSE,
                                  show_axes = TRUE,
                                  axis_len = 1.2,
                                  title = NULL) {
  if (!requireNamespace("rgl", quietly = TRUE)) {
    stop("Package 'rgl' is required. Install it with install.packages('rgl').")
  }
  
  pts <- fibonacci_sphere(n)
  
  rgl::open3d()
  rgl::bg3d("white")
  
  if (is.null(title)) {
    title <- sprintf("Fibonacci Sphere Lattice (N = %d poses)", nrow(pts))
  }
  rgl::title3d(main = title, xlab = "", ylab = "", zlab = "")
  
  # Semi-transparent reference unit sphere
  if (isTRUE(show_sphere))
    rgl::spheres3d(0, 0, 0, radius = 1, color = sphere_col, alpha = sphere_alpha)
  
  # Optional right-handed +X, +Y, +Z axis vectors
  if (isTRUE(show_axes)) {
    origin <- c(0, 0, 0)
    axes_mat <- rbind(
      c(axis_len, 0, 0),
      c(0, axis_len, 0),
      c(0, 0, axis_len)
    )
    axis_cols <- c("#D55E00", "#009E73", "#0072B2")
    for (i in seq_len(3)) {
      rgl::lines3d(rbind(origin, axes_mat[i, ]), col = axis_cols[i], lwd = 2.5)
    }
    rgl::text3d(axes_mat * 1.08, texts = c("+X", "+Y", "+Z"),
                col = axis_cols, cex = 1.1)
  }
  
  # Calibration target points on the unit sphere
  rgl::points3d(pts[, "x"], pts[, "y"], pts[, "z"],
                col = point_col, size = point_size)
  
  # Optional pose labels ("pose_1", "pose_2", ...)
  if (isTRUE(show_labels)) {
    rgl::text3d(pts[, "x"] * 1.06,
                pts[, "y"] * 1.06,
                pts[, "z"] * 1.06,
                texts = rownames(pts),
                cex = 0.75,
                col = "grey20")
  }
  
  rgl::aspect3d(1, 1, 1)
  invisible(pts)
}
