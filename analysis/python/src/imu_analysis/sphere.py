"""Geometry of 3D directions on the unit sphere.

Directions, such as the gravitational acceleration in the axes of the IMU
(which gives the tilt of the head) or a heading vector, are points on the unit
sphere. This module converts them between coordinate systems, projects them on
a flat map (Lambert azimuthal equal-area projection centred on +z), measures
angles between them, and counts them on a triangulated sphere (spherical
histogram). The corresponding plots are in `imu_analysis.sphere_plotting`.

Adapted from angle_visualization (https://github.com/rfayat/angle_visualization),
Copyright (c) 2021 Romain Fayat, MIT License, and from DISSeCT
(https://github.com/rfayat/DISSeCT), Copyright (c) 2023 Romain Fayat, MIT
License: see THIRD_PARTY_LICENSES.md. The projection is re-implemented without
cartopy, and the spherical histogram with the convex hull of the Fibonacci
lattice.
"""

from __future__ import annotations

import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation

from .rotations import fibonacci_sphere

__all__ = [
    "SphereTriangulation",
    "angle_between",
    "cartesian_to_latitude_longitude",
    "cartesian_to_polar",
    "heading_vector",
    "laea_inverse",
    "laea_project",
    "latitude_longitude_to_cartesian",
]


def _as_vectors(v) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    if v.shape[-1] != 3:
        raise ValueError(f"Expected 3D vectors (last dimension of size 3), got shape {v.shape}.")
    return v


# Coordinates ----


def cartesian_to_polar(v, degrees: bool = False) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Spherical coordinates of 3D vectors.

    Parameters
    ----------
    v : array_like, shape (..., 3)
        Vectors (x, y, z).
    degrees : bool, default=False
        Return the angles in degrees instead of radians.

    Returns
    -------
    r : ndarray
        Norm of the vectors.
    inclination : ndarray
        Angle from the +z axis, in [0, pi].
    azimuth : ndarray
        Angle of the projection on the xy plane from the +x axis, towards +y,
        in [-pi, pi].
    """
    v = _as_vectors(v)
    r = np.linalg.norm(v, axis=-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        inclination = np.arccos(np.clip(v[..., 2] / r, -1.0, 1.0))
    azimuth = np.arctan2(v[..., 1], v[..., 0])
    if degrees:
        return r, np.degrees(inclination), np.degrees(azimuth)
    return r, inclination, azimuth


def cartesian_to_latitude_longitude(v, degrees: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Latitude and longitude of 3D vectors, with +z as the north pole.

    The latitude is ``pi/2 - inclination`` (90 deg at +z, -90 deg at -z), the
    longitude is the azimuth, from +x towards +y. See `cartesian_to_polar`.
    """
    _, inclination, azimuth = cartesian_to_polar(v)
    latitude = np.pi / 2 - inclination
    if degrees:
        return np.degrees(latitude), np.degrees(azimuth)
    return latitude, azimuth


def latitude_longitude_to_cartesian(latitude, longitude, degrees: bool = False) -> np.ndarray:
    """Unit vectors from latitudes and longitudes (inverse of `cartesian_to_latitude_longitude`).

    Returns
    -------
    ndarray, shape (..., 3)
    """
    lat, lon = np.asarray(latitude, dtype=float), np.asarray(longitude, dtype=float)
    if degrees:
        lat, lon = np.radians(lat), np.radians(lon)
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], axis=-1)


# Lambert azimuthal equal-area projection ----


def laea_project(v) -> np.ndarray:
    """Project 3D directions on a flat map (Lambert azimuthal equal-area, centred on +z).

    The vectors are normalized, then mapped to a disc of radius 2: +z at the
    centre, the equator on the circle of radius sqrt(2), and -z (the south
    pole) on the outer circle. Equal areas on the sphere have equal areas on
    the map, which makes the map suitable for density plots (e.g.
    `plot_spherical_histogram`). The orientation is cartopy's
    ``LambertAzimuthalEqualArea(central_latitude=90)`` on a unit sphere:
    longitude 0 (+x) points down and longitude 90 deg (+y) to the right.

    Parameters
    ----------
    v : array_like, shape (..., 3)
        3D vectors (their norm is ignored).

    Returns
    -------
    ndarray, shape (..., 2)
        Map coordinates. Zero vectors give NaN.
    """
    v = _as_vectors(v)
    with np.errstate(invalid="ignore", divide="ignore"):
        u = v / np.linalg.norm(v, axis=-1, keepdims=True)
    rho = np.sqrt(np.maximum(0.0, 2.0 * (1.0 - u[..., 2])))  # = 2 sin(colatitude / 2)
    lon = np.arctan2(u[..., 1], u[..., 0])  # the poles get longitude 0, as in cartopy
    return np.stack([rho * np.sin(lon), -rho * np.cos(lon)], axis=-1)


def laea_inverse(xy) -> np.ndarray:
    """Unit vectors from map coordinates (inverse of `laea_project`).

    Points outside the disc of radius 2 give NaN.
    """
    xy = np.asarray(xy, dtype=float)
    rho = np.hypot(xy[..., 0], xy[..., 1])
    with np.errstate(invalid="ignore", divide="ignore"):
        z = 1.0 - rho**2 / 2.0
        r_xy = np.sqrt(np.maximum(0.0, 1.0 - z**2))
        scale = np.where(rho > 0, r_xy / np.where(rho > 0, rho, 1.0), 0.0)
    out = np.stack([-scale * xy[..., 1], scale * xy[..., 0], z], axis=-1)
    out[rho > 2.0 + 1e-12] = np.nan
    return out


# Angles ----


def angle_between(u, v, degrees: bool = True) -> np.ndarray:
    """Angle between two vectors, or between pairs of vectors.

    Parameters
    ----------
    u, v : array_like, shape (..., 3) (or any common last dimension)
        Vectors; broadcast against each other.
    degrees : bool, default=True
        Return degrees instead of radians.
    """
    u, v = np.asarray(u, dtype=float), np.asarray(v, dtype=float)
    dot = np.sum(u * v, axis=-1)
    norms = np.linalg.norm(u, axis=-1) * np.linalg.norm(v, axis=-1)
    # Clip: rounding can push the normalized dot product slightly beyond +-1
    angle = np.arccos(np.clip(dot / norms, -1.0, 1.0))
    return np.degrees(angle) if degrees else angle


def heading_vector(Q, first_sample_azimuth_zero: bool = False) -> np.ndarray:
    """Direction of the IMU's x axis in the Earth frame, from AHRS quaternions.

    With the IMU on the head (x pointing forward), this is the direction the
    head points to, in 3D: its azimuth (projection on the horizontal plane)
    gives the heading, its elevation the pitch. Without a magnetometer the
    azimuth is relative and drifts with the gyroscope bias around the vertical.

    Parameters
    ----------
    Q : array_like, shape (n, 4) or (4,)
        Quaternions ``(w, x, y, z)`` rotating the sensor frame to the Earth
        frame, as returned by `madgwick()`, `mahony()` and `ekf()`.
    first_sample_azimuth_zero : bool, default=False
        Rotate all vectors around the vertical so that the first one has
        azimuth 0 (points towards +x, keeping its elevation).

    Returns
    -------
    ndarray, shape (n, 3) or (3,)

    Notes
    -----
    Same as ``get_azimuth_estimate()`` in DISSeCT, which takes quaternions in
    SciPy's order ``(x, y, z, w)``.
    """
    Q = np.asarray(Q, dtype=float)
    single = Q.ndim == 1
    Q2 = np.atleast_2d(Q)
    heading = Rotation.from_quat(Q2[:, [1, 2, 3, 0]]).apply([1.0, 0.0, 0.0])
    if first_sample_azimuth_zero and len(heading):
        azimuth = np.arctan2(heading[0, 1], heading[0, 0])
        heading = Rotation.from_euler("z", -azimuth).apply(heading)
    return heading[0] if single else heading


# Triangulated sphere and spherical histogram ----


class SphereTriangulation:
    """Triangulated unit sphere, for counting directions per face (spherical histogram).

    The vertices are a Fibonacci lattice (`fibonacci_sphere(n_points,
    include_poles=False)`), and the faces are the triangles of its convex hull
    (a Delaunay triangulation of the sphere): about ``2 * n_points`` faces of
    nearly equal areas.

    Parameters
    ----------
    n_points : int, default=300
        Number of vertices. More vertices give smaller faces (finer
        histogram): the mean face area is about ``4 pi / (2 n_points)`` sr,
        i.e. a face spans about ``sqrt(2 pi / n_points)`` rad (8.3 deg for 300
        points).

    Attributes
    ----------
    vertices : ndarray, shape (n_points, 3)
        Coordinates of the vertices.
    faces : ndarray of int, shape (n_faces, 3)
        Indices of the vertices of each face, counter-clockwise seen from
        outside.
    face_vertices : ndarray, shape (n_faces, 3, 3)
        Coordinates of the vertices of each face.
    face_centroids : ndarray, shape (n_faces, 3)
        Unit vectors through the centre of each face.
    face_areas : ndarray, shape (n_faces,)
        Solid angle of each spherical triangle (sr); they sum to 4 pi.
    edges : ndarray of int, shape (n_edges, 2)
        Pairs of connected vertices.

    Examples
    --------
    >>> tri = SphereTriangulation(300)
    >>> counts = tri.histogram(gravity)            # gravity: (n, 3) array
    >>> density = tri.histogram(gravity, density=True)

    Notes
    -----
    Replaces ``Delaunay_Sphere`` of angle_visualization; the faces differ, as
    the triangulation and the lattice offset are computed differently.
    """

    def __init__(self, n_points: int = 300):
        if isinstance(n_points, bool) or not isinstance(n_points, (int, np.integer)) or n_points < 4:
            raise ValueError("`n_points` must be an integer >= 4.")
        self.vertices = fibonacci_sphere(int(n_points), include_poles=False)
        hull = ConvexHull(self.vertices)
        faces = hull.simplices.copy()
        # Orient the faces counter-clockwise seen from outside
        a, b, c = (self.vertices[faces[:, i]] for i in range(3))
        flip = np.einsum("ij,ij->i", np.cross(b - a, c - a), a + b + c) < 0
        faces[flip] = faces[flip][:, [0, 2, 1]]
        self.faces = faces
        self.face_vertices = self.vertices[faces]
        # Plane of each face: n . x = d, n pointing outwards (d > 0)
        a, b, c = (self.face_vertices[:, i] for i in range(3))
        normals = np.cross(b - a, c - a)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        self._normals = normals
        self._offsets = np.einsum("ij,ij->i", normals, a)
        centroids = a + b + c
        self.face_centroids = centroids / np.linalg.norm(centroids, axis=1, keepdims=True)
        # Solid angle of the spherical triangles (Van Oosterom & Strackee, 1983)
        numerator = np.abs(np.einsum("ij,ij->i", a, np.cross(b, c)))
        denominator = 1.0 + np.einsum("ij,ij->i", a, b) + np.einsum("ij,ij->i", b, c) + np.einsum("ij,ij->i", c, a)
        self.face_areas = 2.0 * np.arctan2(numerator, denominator)
        pairs = np.sort(np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1)
        self.edges = np.unique(pairs, axis=0)

    @property
    def n_faces(self) -> int:
        return len(self.faces)

    def __repr__(self) -> str:
        return f"SphereTriangulation(n_points={len(self.vertices)}, n_faces={self.n_faces})"

    def face_index(self, v, block_size: int = 20000) -> np.ndarray:
        """Index of the face that each direction falls in.

        Parameters
        ----------
        v : array_like, shape (n, 3) or (3,)
            Directions (their norm is ignored).
        block_size : int, default=20000
            Number of vectors processed at once (memory: ``block_size *
            n_faces`` floats).

        Returns
        -------
        ndarray of int, shape (n,) or ()
            Face indices; -1 for zero or non-finite vectors.

        Notes
        -----
        The ray from the centre through ``v`` leaves the convex hull of the
        vertices through exactly one face: the one whose plane it crosses
        first. A direction on an edge goes to one of the adjacent faces.
        """
        v = _as_vectors(v)
        single = v.ndim == 1
        v = np.atleast_2d(v)
        out = np.full(len(v), -1, dtype=np.intp)
        valid = np.isfinite(v).all(axis=1) & (np.linalg.norm(v, axis=1) > 0)
        idx_valid = np.flatnonzero(valid)
        for start in range(0, len(idx_valid), block_size):
            idx = idx_valid[start:start + block_size]
            proj = v[idx] @ self._normals.T  # (block, n_faces)
            with np.errstate(divide="ignore", invalid="ignore"):
                t = np.where(proj > 0, self._offsets / proj, np.inf)
            out[idx] = np.argmin(t, axis=1)
        return out[0] if single else out

    def histogram(self, v, density: bool = False, return_index: bool = False):
        """Count the directions falling in each face (spherical histogram).

        Parameters
        ----------
        v : array_like, shape (n, 3)
            Directions (their norm is ignored); zero or non-finite vectors are
            ignored.
        density : bool, default=False
            Return a probability density per steradian instead of counts:
            counts divided by the face area and by the number of directions,
            so that ``sum(density * face_areas) == 1``. The faces have nearly
            equal areas, but not exactly: use `density` to compare faces.
        return_index : bool, default=False
            Also return the face index of each direction (see `face_index`).

        Returns
        -------
        counts : ndarray, shape (n_faces,)
            Counts (int) or density (float).
        index : ndarray of int, shape (n,)
            Only with ``return_index=True``.
        """
        index = self.face_index(np.atleast_2d(_as_vectors(v)))
        counts = np.bincount(index[index >= 0], minlength=self.n_faces)
        result = counts
        if density:
            total = counts.sum()
            result = counts / (self.face_areas * total) if total else np.zeros(self.n_faces)
        return (result, index) if return_index else result
