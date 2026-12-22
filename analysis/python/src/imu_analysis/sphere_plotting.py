"""Plots of 3D directions: sphere maps and 3D views.

Sphere maps show directions on the unit sphere (e.g. the gravitational
acceleration in the axes of the IMU, which gives the tilt of the head, or a
heading vector) as points of a flat disc, with the Lambert azimuthal
equal-area projection of `imu_analysis.sphere.laea_project`: +z at the centre,
the equator on the circle of radius sqrt(2), -z on the outer circle (radius
2). Start with `sphere_map()`, which draws the grid, then add lines, points or
a spherical histogram:

>>> fig, ax = plt.subplots(figsize=(5, 5))
>>> sphere_map(ax)
>>> plot_sphere_map_gradient(gravity, ax=ax, cmap="viridis")

The 3D helpers draw spheres, arrows, axes, faces and quaternions on
matplotlib's 3D axes.

Adapted from angle_visualization (https://github.com/rfayat/angle_visualization),
Copyright (c) 2021 Romain Fayat, MIT License, and from DISSeCT
(https://github.com/rfayat/DISSeCT), Copyright (c) 2023 Romain Fayat, MIT
License: see THIRD_PARTY_LICENSES.md. The maps are drawn with matplotlib alone
(no cartopy).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.patches import FancyArrowPatch
from mpl_toolkits.mplot3d import proj3d
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

from .sphere import SphereTriangulation, laea_project, latitude_longitude_to_cartesian

__all__ = [
    "fill_sphere_map_faces",
    "plot_arrow_3d",
    "plot_faces_3d",
    "plot_gradient",
    "plot_quaternion_3d",
    "plot_sphere_3d",
    "plot_sphere_map",
    "plot_sphere_map_gradient",
    "plot_spherical_histogram",
    "plot_xyz_3d",
    "scatter_sphere_map",
    "set_axes_equal_3d",
    "sphere_map",
]

RGB = ("#D55E00", "#009E73", "#0072B2")  # x, y, z (same colors as plot_imu)
MAP_RADIUS = 2.0  # radius of the map disc (south pole)


# Helpers ----


def _get_cmap(cmap) -> mcolors.Colormap:
    """Colormap from a Colormap, a name, a list of colors, or seaborn's ``"blend:c1,c2"``."""
    if isinstance(cmap, mcolors.Colormap):
        return cmap
    if isinstance(cmap, str):
        if cmap.startswith("blend:"):
            return mcolors.LinearSegmentedColormap.from_list(cmap, cmap[len("blend:"):].split(","))
        return plt.get_cmap(cmap)
    return mcolors.LinearSegmentedColormap.from_list("custom", list(cmap))


def _ax_2d(ax):
    return plt.gca() if ax is None else ax


def _ax_3d(ax):
    if ax is not None:
        if getattr(ax, "name", "") != "3d":
            raise ValueError("`ax` must be a 3D axis, e.g. fig.add_subplot(projection='3d').")
        return ax
    fig = plt.gcf()
    if fig.axes and getattr(fig.gca(), "name", "") == "3d":
        return fig.gca()
    return fig.add_subplot(projection="3d")


def _break_jumps(xy: np.ndarray, max_jump: float | None) -> np.ndarray:
    """Insert NaN between consecutive map points further apart than `max_jump`.

    A path passing close to the south pole jumps across the map (the pole is
    the whole outer circle): without a break, matplotlib would draw a line
    across the disc.
    """
    if max_jump is None or len(xy) < 2:
        return xy
    jump = np.flatnonzero(np.hypot(*np.diff(xy, axis=0).T) > max_jump)
    return np.insert(xy, jump + 1, np.nan, axis=0) if len(jump) else xy


def _slerp_edges(face_vertices: np.ndarray, n_edge: int) -> np.ndarray:
    """Points along the great-circle edges of spherical polygons, shape (n_faces, n_vertices * n_edge, 3)."""
    a = face_vertices
    b = np.roll(face_vertices, -1, axis=1)
    t = np.linspace(0.0, 1.0, n_edge, endpoint=False)[None, None, :, None]
    p = a[:, :, None, :] * (1 - t) + b[:, :, None, :] * t  # chord, then normalized: great-circle arc
    p /= np.linalg.norm(p, axis=-1, keepdims=True)
    return p.reshape(len(face_vertices), -1, 3)


# Sphere maps ----


def sphere_map(
    ax=None,
    parallels: Sequence[float] = (45.0, 0.0, -45.0),
    meridians: Sequence[float] = (0.0, 90.0, 180.0, 270.0),
    labels: bool = True,
    grid_kw: dict | None = None,
):
    """Prepare a matplotlib axis for a sphere map: grid, outline, equal aspect.

    The map is a Lambert azimuthal equal-area projection centred on +z (see
    `laea_project`). Directions plotted with `plot_sphere_map`,
    `scatter_sphere_map`, `plot_sphere_map_gradient` or
    `plot_spherical_histogram` then appear at their place on the sphere.

    Parameters
    ----------
    ax : matplotlib Axes, optional
        Axis to draw on (default: current axis).
    parallels : sequence of float, default=(45, 0, -45)
        Latitudes of the circles to draw, in degrees (90 = +z, 0 = equator,
        i.e. the xy plane, -90 = -z).
    meridians : sequence of float, default=(0, 90, 180, 270)
        Longitudes of the radial lines to draw, in degrees (0 = +x, 90 = +y).
    labels : bool, default=True
        Label the axis directions (+x, +y, -x, -y) on the outline, and +z at
        the centre.
    grid_kw : dict, optional
        Line properties of the grid (default: thin grey lines).

    Returns
    -------
    matplotlib Axes

    Notes
    -----
    Replaces ``fig.add_subplot(projection=angle_visualization.LAEA)`` and
    ``ax.gridlines()``. Map units: the disc has radius 2 (instead of cartopy's
    1.27e7 m).
    """
    ax = _ax_2d(ax)
    # zorder 1.5: above filled faces (1), below lines (2) and points
    kw = {"color": "0.6", "linewidth": 0.8, "zorder": 1.5}
    kw.update(grid_kw or {})
    circle = np.linspace(0, 2 * np.pi, 361)
    for lat in parallels:
        rho = 2 * np.sin(np.radians(45.0 - lat / 2.0))
        ax.plot(rho * np.cos(circle), rho * np.sin(circle), **kw)
    for lon in meridians:
        xy = laea_project(latitude_longitude_to_cartesian([90.0, -90.0], [lon, lon], degrees=True))
        ax.plot(xy[:, 0], xy[:, 1], **kw)
    outline = {**kw, "color": "0.3", "linewidth": 1.2}
    ax.plot(MAP_RADIUS * np.cos(circle), MAP_RADIUS * np.sin(circle), **outline)
    if labels:
        # On the equator, where the axes cross it; light box: readable over a histogram
        box = {"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none", "alpha": 0.7}
        text_kw = {"ha": "center", "va": "center", "color": "0.25", "fontsize": 9, "bbox": box, "zorder": 3}
        for name, v in (("+x", (1, 0, 0)), ("+y", (0, 1, 0)), ("-x", (-1, 0, 0)), ("-y", (0, -1, 0))):
            x, y = laea_project(v)
            ax.text(x, y, name, **text_kw)
        ax.text(0, 0, "+z", **text_kw)
    ax.set_aspect("equal")
    lim = 1.08 * MAP_RADIUS
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_axis_off()
    return ax


def plot_sphere_map(v, ax=None, max_jump: float | None = 1.0, **kwargs):
    """Plot a path of 3D directions on a sphere map (see `sphere_map`).

    Parameters
    ----------
    v : array_like, shape (n, 3)
        Directions (their norm is ignored), e.g. the gravitational acceleration
        ``ax_G, ay_G, az_G``.
    ax : matplotlib Axes, optional
        Default: current axis.
    max_jump : float or None, default=1.0
        Break the line between consecutive points further apart than this on
        the map (disc of radius 2): paths crossing near -z jump across the map.
        None: never break.
    **kwargs
        Passed to ``ax.plot``.

    Returns
    -------
    list of Line2D

    Notes
    -----
    Replaces ``angle_visualization.plot_projected_euclidean(x, y, z)``.
    """
    ax = _ax_2d(ax)
    xy = _break_jumps(laea_project(v), max_jump)
    return ax.plot(xy[:, 0], xy[:, 1], **kwargs)


def scatter_sphere_map(v, ax=None, **kwargs):
    """Scatter plot of 3D directions on a sphere map (see `sphere_map`).

    ``**kwargs`` are passed to ``ax.scatter`` (e.g. ``c``, ``s``, ``cmap``).
    Replaces ``angle_visualization.scatter_projected_euclidean``.
    """
    ax = _ax_2d(ax)
    xy = laea_project(v)
    return ax.scatter(xy[:, 0], xy[:, 1], **kwargs)


def plot_sphere_map_gradient(v, ax=None, cmap="viridis", max_jump: float | None = 1.0, **kwargs):
    """Plot a path of 3D directions on a sphere map, colored from start to end.

    Parameters
    ----------
    v : array_like, shape (n, 3)
        Directions (their norm is ignored).
    ax : matplotlib Axes, optional
        Default: current axis.
    cmap : Colormap, str or list of colors, default="viridis"
        Colors along the path, from first to last segment. A matplotlib
        colormap or its name, a list of colors, or ``"blend:color1,color2"``
        (as in seaborn).
    max_jump : float or None, default=1.0
        See `plot_sphere_map`.
    **kwargs
        Passed to `LineCollection` (e.g. ``linewidth``).

    Returns
    -------
    LineCollection

    Notes
    -----
    Replaces ``plot_projected_euclidean_gradient()`` of DISSeCT (much faster:
    one LineCollection instead of one line per segment).
    """
    ax = _ax_2d(ax)
    xy = laea_project(v)
    segments = np.stack([xy[:-1], xy[1:]], axis=1)
    colors = _get_cmap(cmap)(np.linspace(0, 1, max(len(segments), 1)))
    if max_jump is not None and len(segments):
        keep = np.hypot(*(segments[:, 1] - segments[:, 0]).T) <= max_jump
        segments, colors = segments[keep], colors[keep]
    lines = LineCollection(segments, colors=colors, **kwargs)
    ax.add_collection(lines)
    return lines


def fill_sphere_map_faces(
    face_vertices,
    face_colors=None,
    edge_colors="face",
    ax=None,
    n_edge: int = 8,
    **kwargs,
):
    """Fill spherical polygons (e.g. the faces of a `SphereTriangulation`) on a sphere map.

    Parameters
    ----------
    face_vertices : array_like, shape (n_faces, n_vertices, 3)
        Vertices of each polygon on the sphere, in order.
    face_colors : color or sequence of colors, optional
        One color, or one per face.
    edge_colors : color, sequence of colors or "face", default="face"
        Edge colors; "face": same as the faces.
    ax : matplotlib Axes, optional
        Default: current axis.
    n_edge : int, default=8
        Points per edge: the edges are great-circle arcs, curved on the map.
    **kwargs
        Passed to `PolyCollection` (e.g. ``alpha``, ``linewidth``).

    Returns
    -------
    PolyCollection

    Notes
    -----
    A polygon containing -z (the south pole, the whole outer circle of the
    map) cannot be drawn and is left out, as in angle_visualization's
    ``fill_projected_faces``. Replaces
    ``angle_visualization.fill_projected_faces_euclidean``.
    """
    ax = _ax_2d(ax)
    fv = np.asarray(face_vertices, dtype=float)
    keep = ~_contains_south_pole(fv)
    polygons = laea_project(_slerp_edges(fv[keep], n_edge))
    faces_kw = dict(kwargs)
    if face_colors is not None:
        fc = np.asarray(mcolors.to_rgba_array(face_colors))
        faces_kw["facecolors"] = fc[keep] if len(fc) == len(fv) else fc
    if not (isinstance(edge_colors, str) and edge_colors == "face"):
        ec = np.asarray(mcolors.to_rgba_array(edge_colors))
        faces_kw["edgecolors"] = ec[keep] if len(ec) == len(fv) else ec
    else:
        faces_kw["edgecolors"] = "face"
    collection = PolyCollection(polygons, **faces_kw)
    ax.add_collection(collection)
    return collection


def _contains_south_pole(face_vertices: np.ndarray) -> np.ndarray:
    """Whether each convex spherical polygon contains -z (either vertex order)."""
    a = face_vertices
    b = np.roll(face_vertices, -1, axis=1)
    # -z is inside if it is on the same side of every edge's great circle, and
    # in the polygon's hemisphere (otherwise it is the antipode of a point inside)
    side = np.einsum("fvi,i->fv", np.cross(a, b), np.array([0.0, 0.0, -1.0]))
    same_side = np.all(side >= 0, axis=1) | np.all(side <= 0, axis=1)
    return same_side & (a.sum(axis=1)[:, 2] < 0)


def plot_spherical_histogram(
    triangulation: SphereTriangulation,
    values,
    ax=None,
    kind: str = "map",
    cmap="viridis",
    vmin: float | None = None,
    vmax: float | None = None,
    norm: mcolors.Normalize | None = None,
    colorbar: bool = True,
    **kwargs,
):
    """Draw a spherical histogram: one color per face of a triangulated sphere.

    Parameters
    ----------
    triangulation : SphereTriangulation
        The triangulation the values were computed on.
    values : array_like, shape (n_faces,)
        One value per face, e.g. ``triangulation.histogram(gravity,
        density=True)``.
    ax : matplotlib Axes, optional
        For ``kind="map"``, a 2D axis prepared with `sphere_map` (default:
        current axis); for ``kind="3d"``, a 3D axis (default: current 3D axis,
        or a new one), whose scales are then made equal (`set_axes_equal_3d`).
    kind : {"map", "3d"}, default="map"
        Sphere map (equal-area: the color is comparable across the map) or
        3D sphere.
    cmap, vmin, vmax, norm
        Color mapping of the values (as in ``plt.scatter``).
    colorbar : bool, default=True
        Add a colorbar.
    **kwargs
        Passed to the collection (e.g. ``alpha``, ``linewidth``).

    Returns
    -------
    PolyCollection or Poly3DCollection
    """
    values = np.asarray(values, dtype=float)
    if values.shape != (triangulation.n_faces,):
        raise ValueError(f"`values` must have one value per face ({triangulation.n_faces}), got shape {values.shape}.")
    norm = norm or mcolors.Normalize(vmin=np.nanmin(values) if vmin is None else vmin,
                                     vmax=np.nanmax(values) if vmax is None else vmax)
    mapper = plt.cm.ScalarMappable(norm=norm, cmap=_get_cmap(cmap))
    colors = mapper.to_rgba(values)
    if kind == "map":
        ax = _ax_2d(ax)
        collection = fill_sphere_map_faces(triangulation.face_vertices, face_colors=colors, ax=ax, **kwargs)
    elif kind == "3d":
        ax = _ax_3d(ax)
        collection = plot_faces_3d(triangulation.face_vertices, face_colors=colors, edge_colors=colors, ax=ax, **kwargs)
        set_axes_equal_3d(ax)
    else:
        raise ValueError('`kind` must be "map" or "3d".')
    if colorbar:
        ax.figure.colorbar(mapper, ax=ax, shrink=0.7)
    return collection


# Lines with a color gradient ----


def plot_gradient(X, ax=None, color=None, cmap=None, **kwargs):
    """Plot a 2D or 3D path with a color gradient from start to end.

    Parameters
    ----------
    X : array_like, shape (n, 2) or (n, 3)
        Points of the path; 3 columns need a 3D axis.
    ax : matplotlib Axes, optional
        Default: current axis (for 3D paths: current 3D axis, or a new one).
    color : color, optional
        Single color, used if `cmap` is None.
    cmap : Colormap, str or list of colors, optional
        Colors along the path (see `plot_sphere_map_gradient`).
    **kwargs
        Passed to `LineCollection` / `Line3DCollection` (e.g. ``linewidth``).

    Returns
    -------
    LineCollection or Line3DCollection

    Notes
    -----
    From ``plot_gradient()`` of DISSeCT.
    """
    X = np.asarray(X, dtype=float)
    if color is None:
        color = kwargs.pop("c", None)
    if cmap is not None:
        color = _get_cmap(cmap)(np.linspace(0, 1, max(len(X) - 1, 1)))
    segments = np.stack([X[:-1], X[1:]], axis=1)
    if X.shape[1] == 2:
        ax = _ax_2d(ax)
        lines = LineCollection(segments, colors=color, **kwargs)
        ax.add_collection(lines)
    elif X.shape[1] == 3:
        ax = _ax_3d(ax)
        lines = Line3DCollection(segments, colors=color, **kwargs)
        ax.add_collection3d(lines)
    else:
        raise ValueError("`X` must have 2 or 3 columns.")
    ax.autoscale_view()
    return lines


# 3D helpers ----


def set_axes_equal_3d(ax=None):
    """Give a 3D axis equal scales on x, y and z, so that spheres look round.

    Sets the three axis ranges to the same span (around their current
    centres) and the box to a cube. Call it after drawing.
    """
    ax = _ax_3d(ax)
    limits = np.array([ax.get_xlim3d(), ax.get_ylim3d(), ax.get_zlim3d()])
    centers = limits.mean(axis=1)
    half_span = 0.5 * np.max(limits[:, 1] - limits[:, 0])
    ax.set_xlim3d(centers[0] - half_span, centers[0] + half_span)
    ax.set_ylim3d(centers[1] - half_span, centers[1] + half_span)
    ax.set_zlim3d(centers[2] - half_span, centers[2] + half_span)
    ax.set_box_aspect((1, 1, 1))
    return ax


def plot_sphere_3d(radius: float = 1.0, origin=(0.0, 0.0, 0.0), steps: int = 10, ax=None, **kwargs):
    """Draw a sphere as a surface on a 3D axis.

    ``steps`` sets the resolution (``2 * steps`` meridians, ``steps``
    parallels); ``**kwargs`` are passed to ``ax.plot_surface`` (e.g.
    ``color="k", alpha=0.1``). From ``plot_sphere()`` of DISSeCT.
    """
    ax = _ax_3d(ax)
    u, v = np.mgrid[0:2 * np.pi:2 * steps * 1j, 0:np.pi:steps * 1j]
    x = radius * np.cos(u) * np.sin(v) + origin[0]
    y = radius * np.sin(u) * np.sin(v) + origin[1]
    z = radius * np.cos(v) + origin[2]
    return ax.plot_surface(x, y, z, **kwargs)


class Arrow3D(FancyArrowPatch):
    """Arrow on a 3D axis, from `origin` to ``origin + vector``."""

    def __init__(self, vector, origin=(0.0, 0.0, 0.0), **kwargs):
        kwargs.setdefault("arrowstyle", "-|>")
        kwargs.setdefault("mutation_scale", 15)
        super().__init__((0, 0), (0, 0), **kwargs)
        self._origin = np.asarray(origin, dtype=float)
        self._vector = np.asarray(vector, dtype=float)

    @property
    def end_points(self) -> np.ndarray:
        """Start and end, shape (2, 3)."""
        return np.vstack([self._origin, self._origin + self._vector])

    def do_3d_projection(self, renderer=None):
        xs, ys, zs = proj3d.proj_transform(*self.end_points.T, self.axes.M)
        self.set_positions((xs[0], ys[0]), (xs[1], ys[1]))
        return np.min(zs)


def plot_arrow_3d(vector, origin=(0.0, 0.0, 0.0), ax=None, adjust_limits: bool = True, margin: float = 0.0, **kwargs):
    """Draw an arrow from `origin` to ``origin + vector`` on a 3D axis.

    ``adjust_limits`` extends the axis limits (with `margin`) so that the arrow
    is visible. ``**kwargs`` are passed to `FancyArrowPatch` (e.g. ``color``,
    ``lw``, ``arrowstyle``, ``mutation_scale``). From ``Arrow3D.add_arrow`` of
    angle_visualization.

    Returns
    -------
    Arrow3D
    """
    ax = _ax_3d(ax)
    arrow = Arrow3D(vector, origin=origin, **kwargs)
    ax.add_artist(arrow)
    if adjust_limits:
        pts = arrow.end_points
        for get, set_, k in ((ax.get_xlim, ax.set_xlim, 0), (ax.get_ylim, ax.set_ylim, 1), (ax.get_zlim, ax.set_zlim, 2)):
            lo, hi = get()
            set_(min(lo, pts[:, k].min() - margin), max(hi, pts[:, k].max() + margin))
    return arrow


def plot_xyz_3d(length: float = 1.0, origin=None, ax=None, colors=RGB, arrows: bool = False, V=None, **kwargs):
    """Draw the x, y and z axes (or the columns of `V`) from a common origin on a 3D axis.

    Parameters
    ----------
    length : float, default=1.0
        Length of the unit vectors drawn (ignored if `V` is given).
    origin : array_like, shape (3,), optional
        Common origin (default: 0).
    ax : 3D Axes, optional
    colors : sequence of 3 colors, default=RGB
        Colors of x, y, z (same as `plot_imu`).
    arrows : bool, default=False
        Draw arrows instead of lines.
    V : array_like, shape (3, 3), optional
        Vectors to draw, as columns (e.g. a rotation matrix: the axes of a
        rotated frame). Default: ``length * identity``.
    **kwargs
        Passed to ``ax.plot`` (lines) or `plot_arrow_3d` (arrows).

    Notes
    -----
    From ``plot_xyz()`` of DISSeCT (lines) and ``Arrow3D.add_xyz`` of
    angle_visualization (arrows).
    """
    ax = _ax_3d(ax)
    origin = np.zeros(3) if origin is None else np.asarray(origin, dtype=float)
    V = length * np.eye(3) if V is None else np.asarray(V, dtype=float)
    out = []
    for c, v in zip(colors, V.T):
        if arrows:
            out.append(plot_arrow_3d(v, origin=origin, ax=ax, color=c, **kwargs))
        else:
            out += ax.plot(*np.c_[origin, origin + v], color=c, **kwargs)
    return out


def plot_faces_3d(faces, face_colors=None, edge_colors=None, ax=None, **kwargs):
    """Draw polygons on a 3D axis (e.g. ``SphereTriangulation(...).face_vertices``).

    ``faces`` has shape (n_faces, n_vertices, 3); ``**kwargs`` are passed to
    `Poly3DCollection`. From ``plot_faces`` of angle_visualization.

    Returns
    -------
    Poly3DCollection
    """
    ax = _ax_3d(ax)
    collection = Poly3DCollection(np.asarray(faces, dtype=float), **kwargs)
    if face_colors is not None:
        collection.set_facecolor(face_colors)
    if edge_colors is not None:
        collection.set_edgecolor(edge_colors)
    ax.add_collection3d(collection)
    return collection


def plot_quaternion_3d(q, radius: float = 1.0, origin=(0.0, 0.0, 0.0), ax=None, tol: float = 1e-7) -> dict[str, Any]:
    """Draw a quaternion on a 3D axis: a vector as an arrow, a rotation as its axis.

    Parameters
    ----------
    q : array_like, shape (4,)
        Quaternion ``(w, x, y, z)``. A pure quaternion (``w == 0``) is drawn as
        the arrow ``(x, y, z)``; a unit quaternion (a rotation) as an arrow
        along its rotation axis, of length ``2 * radius``, through a
        translucent sphere of radius `radius` centred on `origin`.
    radius, origin
        Size and centre of the drawing of a rotation.
    ax : 3D Axes, optional
    tol : float, default=1e-7
        Tolerance for ``w == 0`` and for a unit norm.

    Returns
    -------
    dict
        The artists drawn (``"arrow"``, and ``"sphere"`` for a rotation), and
        for a rotation its ``"angle"`` (rad).

    Notes
    -----
    From ``Quaternion3D.add_quaternion`` of angle_visualization, without the
    numpy-quaternion dependency.
    """
    ax = _ax_3d(ax)
    q = np.asarray(q, dtype=float)
    w, vec = q[0], q[1:]
    style = {"color": "k", "lw": 3, "arrowstyle": "-|>", "mutation_scale": 20}
    if abs(w) < tol:
        return {"arrow": plot_arrow_3d(vec, origin=origin, ax=ax, **style)}
    if abs(np.linalg.norm(q) - 1) >= tol:
        raise ValueError("Expected a quaternion representing a vector (w = 0) or a rotation (unit norm).")
    axis = 2 * radius * vec / np.linalg.norm(vec)
    start = np.asarray(origin, dtype=float) - axis / 2
    arrow = plot_arrow_3d(axis, origin=start, ax=ax, **style)
    sphere = plot_sphere_3d(radius=radius, origin=origin, ax=ax, color="grey", alpha=0.5)
    return {"arrow": arrow, "sphere": sphere, "angle": 2 * np.arctan2(np.linalg.norm(vec), w)}
