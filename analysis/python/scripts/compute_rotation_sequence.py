import math
from collections.abc import Sequence
from typing import Any

import numpy as np

# Rotation matrices ----

def rot_y(theta: float) -> np.ndarray:
    """Construct a 3x3 right-handed pitch rotation matrix R_y(theta) about the +Y axis."""
    c = math.cos(theta)
    s = math.sin(theta)
    return np.array([
        [c, 0.0, s],
        [0.0, 1.0, 0.0],
        [-s, 0.0, c],
    ], dtype=float)


def rot_x(phi: float) -> np.ndarray:
    """Construct a 3x3 right-handed roll rotation matrix R_x(phi) about the +X axis."""
    c = math.cos(phi)
    s = math.sin(phi)
    return np.array([
        [1.0, 0.0, 0.0],
        [0.0, c, -s],
        [0.0, s, c],
    ], dtype=float)


# Inverse angle calculation ----

def format_p(p: Sequence[float], tol: float = 1e-12) -> np.ndarray:
    """Validate a 3D target vector `p`, reject near-zero vectors below `tol`,
    and return its unit-length vector on the unit sphere.
    """
    arr = np.asarray(p, dtype=float)

    if arr.ndim != 1 or arr.size != 3 or np.any(np.isnan(arr)) or np.any(np.isinf(arr)):
        raise ValueError("`p` must be a numeric vector of length 3.")

    norm_p = float(np.linalg.norm(arr))
    if norm_p < tol:
        raise ValueError("`target` cannot be the zero vector.")

    return arr / norm_p


def angles_from_target(p: Sequence[float], tol: float = 1e-12) -> tuple[float, float]:
    """Compute pitch (theta about +Y) and roll (phi about +X) angles in radians
    for a normalized 3D target vector `p`, setting `phi = 0` near the +/-X poles.
    """
    unit_p = format_p(p, tol=tol)

    # Clamp x to [-1, 1] to prevent domain errors from floating-point rounding in asin()
    x = max(-1.0, min(1.0, float(unit_p[0])))

    # Solve for pitch angle theta in [-pi/2, pi/2] from x = sin(theta)
    theta = math.asin(x)

    # Solve for roll angle phi in [-pi, pi] from y = -cos(theta)*sin(phi) and z = cos(theta)*cos(phi).
    # At the +/-X poles (|x| ~ 1, cos(theta) ~ 0), roll around X leaves the point unchanged, so phi = 0.
    if abs(abs(x) - 1.0) < tol:
        phi = 0.0
    else:
        phi = math.atan2(-float(unit_p[1]), float(unit_p[2]))

    return theta, phi


# Target poses distribution ----

def fibonacci_sphere(n: int) -> np.ndarray:
    """Generate N approximately evenly-distributed points on the unit sphere
    using a Fibonacci spiral lattice. Returns an (n, 3) array with columns (x, y, z).
    """
    if isinstance(n, bool) or not isinstance(n, (int, np.integer)) or n < 1:
        raise ValueError("`n` must be a positive integer.")

    n_int = int(n)
    if n_int == 1:
        return np.array([[0.0, 0.0, 1.0]], dtype=float)

    golden_angle = math.pi * (3.0 - math.sqrt(5.0))
    idx = np.arange(n_int, dtype=float)

    z = 1.0 - 2.0 * idx / (n_int - 1)
    radius_xy = np.sqrt(np.maximum(0.0, 1.0 - z ** 2))
    azim = golden_angle * idx

    x = radius_xy * np.cos(azim)
    y = radius_xy * np.sin(azim)

    return np.column_stack((x, y, z))


# Pitch-roll angle series ----

def generate_pitch_roll_poses(n: int, tol: float = 1e-12) -> np.ndarray:
    """Generate an (N, 7) array of target sphere coordinates and pitch-roll angles
    for N evenly distributed poses on the unit sphere.
    Columns: x, y, z (target unit vector), theta_rad, phi_rad (radians),
             theta_deg, phi_deg (degrees).
    """
    targets = fibonacci_sphere(n)
    angles_rad = np.array([angles_from_target(row, tol=tol) for row in targets], dtype=float)
    angles_deg = np.degrees(angles_rad)
    return np.column_stack((targets, angles_rad, angles_deg))


# Camera view & 3D plotting (rgl equivalent via matplotlib) ----

def view_matrix_from_pos(
    pos: Sequence[float],
    up_vec: Sequence[float] = (0.0, 0.0, 1.0),
) -> np.ndarray:
    """Construct a 4x4 camera view matrix looking from `pos` toward the origin (0, 0, 0)
    using `up_vec` as the world up reference to orient screen right, up, and out axes.
    """
    pos_arr = np.asarray(pos, dtype=float)
    up_arr = np.asarray(up_vec, dtype=float)

    out_dir = pos_arr / np.linalg.norm(pos_arr)   # Points from origin (0,0,0) toward viewer
    fwd_dir = -out_dir                             # Points from viewer toward origin (0,0,0)

    right_raw = np.cross(fwd_dir, up_arr)
    right_dir = right_raw / np.linalg.norm(right_raw)

    up_dir = np.cross(right_dir, fwd_dir)

    m = np.eye(4, dtype=float)
    m[0, :3] = right_dir
    m[1, :3] = up_dir
    m[2, :3] = out_dir
    return m


def _set_axes_equal_3d(ax: Any) -> None:
    """Set equal aspect scaling across X, Y, and Z axes in a 3D matplotlib plot."""
    limits = np.array([ax.get_xlim3d(), ax.get_ylim3d(), ax.get_zlim3d()])
    centers = limits.mean(axis=1)
    half_span = 0.5 * np.max(limits[:, 1] - limits[:, 0])
    ax.set_xlim3d([centers[0] - half_span, centers[0] + half_span])
    ax.set_ylim3d([centers[1] - half_span, centers[1] + half_span])
    ax.set_zlim3d([centers[2] - half_span, centers[2] + half_span])


def plot_pitch_roll_sequence(
    target: Sequence[float],
    tol: float = 1e-12,
    plot: bool = True,
    n_steps: int = 100,
    clear_scene: bool = True,
    view_pos: Sequence[float] = (-0.5, -0.5, 0.5),
) -> dict[str, Any]:
    """Compute pitch (theta) and roll (phi) angles on the unit sphere from v0 = (0, 0, 1)
    to a normalized target vector `target`, and optionally visualize the two-step
    rotation arcs in 3D.
    """
    p = format_p(target, tol=tol)
    theta, phi = angles_from_target(target, tol=tol)

    # Initial reference unit vector at zero rotation (theta = 0, phi = 0)
    v0 = np.array([0.0, 0.0, 1.0], dtype=float)

    # Intermediate point v1 on the unit sphere after applying first rotation R_y(theta) to v0
    v1 = rot_y(theta) @ v0

    if plot:
        import matplotlib.pyplot as plt

        theta_seq = np.linspace(0.0, theta, n_steps)
        pitch_arc = np.array([rot_y(th) @ v0 for th in theta_seq])

        phi_seq = np.linspace(0.0, phi, n_steps)
        roll_arc = np.array([rot_x(ph) @ v1 for ph in phi_seq])

        if clear_scene:
            fig = plt.figure(figsize=(7, 7), facecolor="white")
            ax = fig.add_subplot(111, projection="3d")
        else:
            fig = plt.gcf()
            ax = fig.gca()

        ax.set_facecolor("white")

        # Semi-transparent unit sphere
        u = np.linspace(0.0, 2.0 * np.pi, 36)
        v = np.linspace(0.0, np.pi, 24)
        sx = np.outer(np.cos(u), np.sin(v))
        sy = np.outer(np.sin(u), np.sin(v))
        sz = np.outer(np.ones_like(u), np.cos(v))
        ax.plot_surface(sx, sy, sz, color="#D9E2EC", alpha=0.22, edgecolor="none")
        ax.plot_wireframe(sx, sy, sz, color="#BCCCDC", alpha=0.25, linewidth=0.5, rstride=4, cstride=4)

        # Signed coordinate axes and labels
        axis_len = 1.35
        ax.plot([-axis_len, axis_len], [0.0, 0.0], [0.0, 0.0], color="#D64545", linewidth=1.5)
        ax.plot([0.0, 0.0], [-axis_len, axis_len], [0.0, 0.0], color="#2F9E44", linewidth=1.5)
        ax.plot([0.0, 0.0], [0.0, 0.0], [-axis_len, axis_len], color="#1971C2", linewidth=1.5)

        ax.text(axis_len + 0.08, 0.0, 0.0, "+X", color="#D64545", fontweight="bold")
        ax.text(0.0, axis_len + 0.08, 0.0, "+Y", color="#2F9E44", fontweight="bold")
        ax.text(0.0, 0.0, axis_len + 0.08, "+Z", color="#1971C2", fontweight="bold")

        # Pitch arc (v0 -> v1) and roll arc (v1 -> p)
        ax.plot(pitch_arc[:, 0], pitch_arc[:, 1], pitch_arc[:, 2], color="#E67700", linewidth=3.0, label="Pitch arc")
        ax.plot(roll_arc[:, 0], roll_arc[:, 1], roll_arc[:, 2], color="#7048E8", linewidth=3.0, label="Roll arc")

        # Key waypoints: v0, v1, p
        pts = np.vstack((v0, v1, p))
        pt_cols = ["#1971C2", "#E67700", "#C92A2A"]
        ax.scatter(pts[:, 0], pts[:, 1], pts[:, 2], c=pt_cols, s=60, depthshade=True)

        labels = [
            "Start (0,0,1)",
            f"After Pitch ({math.degrees(theta):.1f}°)",
            f"Target (Roll {math.degrees(phi):.1f}°)",
        ]
        for pt, lbl, col in zip(pts * 1.12, labels, pt_cols):
            ax.text(pt[0], pt[1], pt[2], lbl, color=col, fontsize=9, fontweight="bold")

        # Orient camera from `view_pos` toward origin
        vp = np.asarray(view_pos, dtype=float)
        xy_dist = math.hypot(vp[0], vp[1])
        elev_deg = math.degrees(math.atan2(vp[2], xy_dist))
        azim_deg = math.degrees(math.atan2(vp[1], vp[0]))
        ax.view_init(elev=elev_deg, azim=azim_deg)

        ax.set_xlabel("X")
        ax.set_ylabel("Y")
        ax.set_zlabel("Z")
        _set_axes_equal_3d(ax)
        plt.tight_layout()
        plt.show()

    return {
        "target": p,
        "intermediate": v1,
        "theta_rad": theta,
        "phi_rad": phi,
        "theta_deg": math.degrees(theta),
        "phi_deg": math.degrees(phi),
    }


def plot_fibonacci_sphere(
    n: int,
    show_sphere: bool = True,
    sphere_alpha: float = 0.12,
    sphere_col: str = "#CCCCCC",
    point_col: str = "firebrick",
    point_size: float = 36.0,
    show_labels: bool = False,
    show_axes: bool = True,
    axis_len: float = 1.2,
    title: str | None = None,
) -> np.ndarray:
    """Plot N target points generated by fibonacci_sphere(n) on the unit sphere in 3D."""
    import matplotlib.pyplot as plt

    pts = fibonacci_sphere(n)

    fig = plt.figure(figsize=(7, 7), facecolor="white")
    ax = fig.add_subplot(111, projection="3d")
    ax.set_facecolor("white")

    if title is None:
        title = f"Fibonacci Sphere Lattice (N = {pts.shape[0]} poses)"
    ax.set_title(title)

    if show_sphere:
        u = np.linspace(0.0, 2.0 * np.pi, 36)
        v = np.linspace(0.0, np.pi, 24)
        sx = np.outer(np.cos(u), np.sin(v))
        sy = np.outer(np.sin(u), np.sin(v))
        sz = np.outer(np.ones_like(u), np.cos(v))
        ax.plot_surface(sx, sy, sz, color=sphere_col, alpha=sphere_alpha, edgecolor="none")

    if show_axes:
        axes_vecs = [
            ([0.0, axis_len], [0.0, 0.0], [0.0, 0.0], "#D55E00", "+X"),
            ([0.0, 0.0], [0.0, axis_len], [0.0, 0.0], "#009E73", "+Y"),
            ([0.0, 0.0], [0.0, 0.0], [0.0, axis_len], "#0072B2", "+Z"),
        ]
        for xs, ys, zs, col, lbl in axes_vecs:
            ax.plot(xs, ys, zs, color=col, linewidth=2.0)
            ax.text(xs[1] * 1.08, ys[1] * 1.08, zs[1] * 1.08, lbl, color=col, fontweight="bold")

    ax.scatter(pts[:, 0], pts[:, 1], pts[:, 2], c=point_col, s=point_size)

    if show_labels:
        for i, pt in enumerate(pts * 1.06, start=1):
            ax.text(pt[0], pt[1], pt[2], f"pose_{i}", fontsize=8, color="0.25")

    _set_axes_equal_3d(ax)
    ax.set_box_aspect((1.0, 1.0, 1.0))
    plt.tight_layout()
    plt.show()

    return pts