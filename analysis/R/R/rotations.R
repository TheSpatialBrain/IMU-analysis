# Rotation matrices ----

#' Pitch Rotation Matrix About the +Y Axis
#'
#' Builds the 3 x 3 right-handed rotation matrix \eqn{R_y(\theta)}.
#' \code{matrix()} fills column by column, so the columns are
#' \eqn{(\cos\theta, 0, \sin\theta)^T}, \eqn{(0, 1, 0)^T} and
#' \eqn{(-\sin\theta, 0, \cos\theta)^T}.
#'
#' @param theta Numeric scalar. Pitch angle in radians.
#'
#' @return A 3 x 3 numeric rotation matrix.
#'
#' @seealso \code{rot_x()}, \code{plot_pitch_roll_sequence()}
#' @keywords internal
rot_y <- function(theta) {
  matrix(c(
    cos(theta), 0, -sin(theta),
    0,          1,  0,
    sin(theta), 0,  cos(theta)
  ), nrow = 3, ncol = 3)
}

#' Roll Rotation Matrix About the +X Axis
#'
#' Builds the 3 x 3 right-handed rotation matrix \eqn{R_x(\phi)}.
#' \code{matrix()} fills column by column, so the columns are
#' \eqn{(1, 0, 0)^T}, \eqn{(0, \cos\phi, -\sin\phi)^T} and
#' \eqn{(0, \sin\phi, \cos\phi)^T}.
#'
#' @param phi Numeric scalar. Roll angle in radians.
#'
#' @return A 3 x 3 numeric rotation matrix.
#'
#' @seealso \code{rot_y()}, \code{plot_pitch_roll_sequence()}
#' @keywords internal
rot_x <- function(phi) {
  matrix(c(
    1,  0,        0,
    0,  cos(phi), sin(phi),
    0, -sin(phi), cos(phi)
  ), nrow = 3, ncol = 3)
}


# Inverse angle calculation ----

#' Validate and Normalize a 3D Target Vector
#'
#' Checks that \code{p} is a numeric vector of length 3 without \code{NA},
#' rejects vectors whose norm is below \code{tol}, and rescales \code{p} to
#' unit length.
#'
#' @param p Numeric vector of length 3 (target direction).
#' @param tol Numeric scalar (default = \code{1e-12}). Smallest accepted norm.
#'
#' @return Numeric vector of length 3 with unit Euclidean norm.
#'
#' @keywords internal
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

#' Pitch and Roll Angles That Bring (0, 0, 1) Onto a Target Direction
#'
#' Computes the pitch angle \eqn{\theta} (rotation about +Y) and roll angle
#' \eqn{\phi} (rotation about +X) such that
#' \eqn{R_x(\phi) R_y(\theta) (0, 0, 1)^T = p}, where \eqn{p} is the
#' normalized target. With \eqn{p = (x, y, z)}: \eqn{x = \sin\theta},
#' \eqn{y = -\cos\theta \sin\phi} and \eqn{z = \cos\theta \cos\phi}.
#'
#' @param p Numeric vector of length 3. Target direction (need not be unit
#'   length; it is normalized first).
#' @param tol Numeric scalar (default = \code{1e-12}). Tolerance used to detect
#'   the +/-X poles, where roll leaves the point unchanged and \eqn{\phi} is
#'   set to 0.
#'
#' @return Named numeric vector \code{c(theta = , phi = )} in radians, with
#'   \eqn{\theta \in [-\pi/2, \pi/2]} and \eqn{\phi \in [-\pi, \pi]}.
#'
#' @examples
#' angles_from_target(c(0, -1, 0))   # theta = 0, phi = pi/2
#' angles_from_target(c(1, 1, 1))
#'
#' @seealso \code{generate_pitch_roll_poses()}, \code{plot_pitch_roll_sequence()}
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

#' Evenly Spread Points on the Unit Sphere (Fibonacci Lattice)
#'
#' Generates \code{n} approximately evenly distributed points on the unit
#' sphere using a Fibonacci (golden-angle) spiral. The first point is the
#' north pole \eqn{(0, 0, 1)} and the last the south pole \eqn{(0, 0, -1)};
#' \eqn{z} decreases linearly between them.
#'
#' @param n Positive integer. Number of points (calibration poses).
#' @param include_poles Logical (default \code{TRUE}). With \code{FALSE}, the
#'   heights are offset by half a step (\eqn{z} from \eqn{1 - 1/n} to
#'   \eqn{-1 + 1/n}), so that no point lies on a pole: used by
#'   \code{sphere_triangulation()}, as the south pole cannot be drawn on a
#'   sphere map.
#'
#' @return Numeric matrix with \code{n} rows (named \code{"pose_1"},
#'   \code{"pose_2"}, ...) and columns \code{x}, \code{y}, \code{z}.
#'
#' @examples
#' fibonacci_sphere(5)
#' fibonacci_sphere(5, include_poles = FALSE)
#'
#' @seealso \code{generate_pitch_roll_poses()}, \code{plot_fibonacci_sphere()},
#'   \code{sphere_triangulation()}
#' @export
fibonacci_sphere <- function(n, include_poles = TRUE) {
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
  
  z <- if (include_poles) 1 - 2 * idx / (n - 1) else 1 - (2 * idx + 1) / n
  radius_xy <- sqrt(pmax(0, 1 - z^2))
  azim <- golden_angle * idx
  
  x <- radius_xy * cos(azim)
  y <- radius_xy * sin(azim)
  
  pts <- cbind(x = x, y = y, z = z)
  rownames(pts) <- paste0("pose_", seq_len(n))
  pts
}


# Pitch-roll angle series ----

#' Pitch-Roll Angle Pairs for Evenly Distributed Calibration Poses
#'
#' Places \code{n} target directions on the unit sphere with
#' \code{fibonacci_sphere()} and computes, for each, the pitch and roll angles
#' (\code{angles_from_target()}) that bring the IMU from \eqn{(0, 0, 1)} to
#' that direction.
#'
#' @param n Positive integer. Number of poses.
#' @param tol Numeric scalar (default = \code{1e-12}). Passed to
#'   \code{angles_from_target()}.
#'
#' @return Numeric matrix with \code{n} rows (named \code{"pose_1"}, ...) and
#'   7 columns: \code{x}, \code{y}, \code{z} (target unit vector),
#'   \code{theta_rad}, \code{phi_rad} (radians), \code{theta_deg},
#'   \code{phi_deg} (degrees).
#'
#' @examples
#' poses <- generate_pitch_roll_poses(10)
#' poses[, c("theta_deg", "phi_deg")]
#'
#' @seealso \code{fibonacci_sphere()}, \code{angles_from_target()}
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

#' Camera View Matrix Looking at the Origin
#'
#' Builds a 4 x 4 \code{rgl} user matrix for a camera placed in direction
#' \code{pos} and looking at the origin, with \code{up_vec} as the world up
#' direction. Rows 1-3 hold the screen right, up and out axes.
#'
#' @param pos Numeric vector of length 3. Camera direction (from the origin).
#' @param up_vec Numeric vector of length 3 (default = \code{c(0, 0, 1)}).
#'   World up direction; must not be parallel to \code{pos}.
#'
#' @return A 4 x 4 numeric matrix for \code{rgl::view3d(userMatrix = )}.
#'
#' @keywords internal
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

#' Visualize the Pitch-Then-Roll Rotation to a Target Direction
#'
#' Computes the pitch (\eqn{\theta}, about +Y) and roll (\eqn{\phi}, about
#' +X) angles that bring \eqn{v_0 = (0, 0, 1)} onto \code{target}, and
#' optionally draws the two rotation arcs on a 3D unit sphere with
#' \code{rgl}: the pitch arc from \eqn{v_0} to the intermediate point
#' \eqn{v_1 = R_y(\theta) v_0} (orange), then the roll arc from \eqn{v_1} to
#' the target (purple), with signed X, Y and Z axes.
#'
#' @param target Numeric vector of length 3. Target direction (normalized
#'   internally).
#' @param tol Numeric scalar (default = \code{1e-12}). Passed to
#'   \code{angles_from_target()}.
#' @param plot Logical (default = \code{TRUE}). If \code{TRUE}, draw the 3D
#'   scene (requires the \code{rgl} package).
#' @param n_steps Integer (default = 100). Number of points sampled along each
#'   rotation arc.
#' @param clear_scene Logical (default = \code{TRUE}). If \code{TRUE}, open a
#'   new \code{rgl} device with a white background before drawing.
#' @param view_pos Numeric vector of length 3 (default =
#'   \code{c(-0.5, -0.5, 0.5)}). Camera direction, looking at the origin with
#'   +Z up.
#'
#' @return Invisibly, a list with \code{target} (unit target vector),
#'   \code{intermediate} (\eqn{v_1}), \code{theta_rad}, \code{phi_rad},
#'   \code{theta_deg} and \code{phi_deg}.
#'
#' @examples
#' res <- plot_pitch_roll_sequence(c(1, 1, 1), plot = FALSE)
#' res$theta_deg
#' res$phi_deg
#' \dontrun{
#' plot_pitch_roll_sequence(c(1, 1, 1))  # requires rgl
#' }
#'
#' @seealso \code{angles_from_target()}, \code{plot_fibonacci_sphere()}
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
    if (!requireNamespace("rgl", quietly = TRUE)) {
      stop("Package 'rgl' is required. Install it with install.packages('rgl').")
    }
    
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
        sprintf("After Pitch (%.1f\u00b0)", theta * 180 / pi),
        sprintf("Target (Roll %.1f\u00b0)", phi * 180 / pi)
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

#' Plot Fibonacci-Lattice Calibration Targets on the Unit Sphere
#'
#' Draws the \code{n} target points from \code{fibonacci_sphere()} on a 3D
#' unit sphere with \code{rgl}, optionally with a translucent reference
#' sphere, +X/+Y/+Z axes and pose labels.
#'
#' @param n Positive integer. Number of target points.
#' @param show_sphere Logical (default = \code{TRUE}). Draw a translucent unit
#'   sphere.
#' @param sphere_alpha Numeric between 0 and 1 (default = 0.12). Sphere opacity.
#' @param sphere_col Character (default = \code{"grey80"}). Sphere color.
#' @param point_col Character (default = \code{"firebrick"}). Point color.
#' @param point_size Numeric (default = 8). Point size in pixels.
#' @param show_labels Logical (default = \code{FALSE}). Label points
#'   \code{"pose_1"}, \code{"pose_2"}, ...
#' @param show_axes Logical (default = \code{TRUE}). Draw +X, +Y and +Z axes.
#' @param axis_len Numeric (default = 1.2). Length of the drawn axes.
#' @param title Character or \code{NULL} (default). Plot title; if
#'   \code{NULL}, a title stating the number of poses is used.
#'
#' @return Invisibly, the \code{n} x 3 matrix of points from
#'   \code{fibonacci_sphere()}.
#'
#' @examples
#' \dontrun{
#' plot_fibonacci_sphere(10, show_labels = TRUE)  # requires rgl
#' }
#'
#' @seealso \code{fibonacci_sphere()}, \code{plot_pitch_roll_sequence()}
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
