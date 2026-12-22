"""Tests for imu_analysis.sphere and imu_analysis.sphere_plotting.

Run from `analysis/python`:  uv run pytest
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.collections import LineCollection, PolyCollection
from scipy.spatial.transform import Rotation

import imu_analysis as ia
from imu_analysis.sphere_plotting import _contains_south_pole, _get_cmap

RNG = np.random.default_rng(0)

# Reference: cartopy's LambertAzimuthalEqualArea(central_latitude=90) on a unit sphere
LAT = [90, 60, 30, 0, 0, -30, -60, -89, 45]
LON = [0, 0, 45, 90, -90, 180, -135, 10, 30]
CARTOPY_XY = [
    [0.0, 0.0], [0.0, -0.517638090205], [0.707106781187, -0.707106781187],
    [1.414213562373, -0.0], [-1.414213562373, -0.0], [0.0, 1.732050807569],
    [-1.366025403784, 1.366025403784], [0.347283131353, -1.969540509101],
    [0.382683432365, -0.662827148071],
]


def random_directions(n):
    v = RNG.normal(size=(n, 3))
    return v / np.linalg.norm(v, axis=1, keepdims=True)


# Coordinates and projection ----


def test_laea_matches_cartopy():
    v = ia.latitude_longitude_to_cartesian(LAT, LON, degrees=True)
    np.testing.assert_allclose(ia.laea_project(v), CARTOPY_XY, atol=1e-9)
    np.testing.assert_allclose(ia.laea_project(3.7 * v), CARTOPY_XY, atol=1e-9)  # norm ignored


def test_laea_poles_and_inverse():
    np.testing.assert_allclose(ia.laea_project([0, 0, 1]), [0, 0], atol=1e-12)
    np.testing.assert_allclose(ia.laea_project([0, 0, -1]), [0, -2], atol=1e-12)
    assert np.isnan(ia.laea_project([0, 0, 0])).all()
    v = random_directions(1000)
    np.testing.assert_allclose(ia.laea_inverse(ia.laea_project(v)), v, atol=1e-10)
    assert np.isnan(ia.laea_inverse([2.5, 0])).all()


def test_laea_is_equal_area():
    r = np.hypot(*ia.laea_project(random_directions(200_000)).T)
    # uniform directions: fraction within radius r is (r / 2)^2
    for radius in (0.5, 1.0, np.sqrt(2), 1.8):
        assert abs((r < radius).mean() - (radius / 2) ** 2) < 0.005


def test_coordinates_round_trip():
    v = random_directions(100)
    lat, lon = ia.cartesian_to_latitude_longitude(v, degrees=True)
    np.testing.assert_allclose(ia.latitude_longitude_to_cartesian(lat, lon, degrees=True), v, atol=1e-12)
    r, inc, az = ia.cartesian_to_polar(2 * v)
    np.testing.assert_allclose(np.degrees(az), lon)
    np.testing.assert_allclose(r, 2)
    np.testing.assert_allclose(np.pi / 2 - inc, np.radians(lat))
    with pytest.raises(ValueError, match="3D vectors"):
        ia.laea_project([1, 2])


# Angles ----


def test_angle_between():
    assert ia.angle_between([1, 0, 0], [0, 2, 0]) == pytest.approx(90)
    assert ia.angle_between([1, 0, 0], [-1, 0, 0], degrees=False) == pytest.approx(np.pi)
    u, v = random_directions(10), random_directions(10)
    np.testing.assert_allclose(ia.angle_between(u, v), np.degrees(np.arccos(np.sum(u * v, axis=1))), atol=1e-6)


def test_heading_vector():
    Q = Rotation.random(50, random_state=1).as_quat()[:, [3, 0, 1, 2]]  # (w, x, y, z)
    H = ia.heading_vector(Q)
    # DISSeCT's get_azimuth_estimate: R.from_quat(q_xyzw).apply([1, 0, 0])
    np.testing.assert_allclose(H, Rotation.from_quat(Q[:, [1, 2, 3, 0]]).apply([1, 0, 0]), atol=1e-12)
    # vertical component of the heading = x component of the gravity in the sensor frame
    np.testing.assert_allclose(H[:, 2], ia.gravity_in_sensor_frame(Q)[:, 0], atol=1e-12)
    H0 = ia.heading_vector(Q, first_sample_azimuth_zero=True)
    assert abs(np.arctan2(H0[0, 1], H0[0, 0])) < 1e-12
    np.testing.assert_allclose(H0[:, 2], H[:, 2], atol=1e-12)  # elevations unchanged
    np.testing.assert_allclose(ia.angle_between(H0[1:], H0[:-1]), ia.angle_between(H[1:], H[:-1]), atol=1e-6)
    assert ia.heading_vector(Q[0]).shape == (3,)


# Triangulation and histogram ----


def test_fibonacci_sphere_without_poles():
    n = 300
    with_poles = ia.fibonacci_sphere(n)
    np.testing.assert_allclose(with_poles[[0, -1], 2], [1, -1])
    p = ia.fibonacci_sphere(n, include_poles=False)
    np.testing.assert_allclose(np.linalg.norm(p, axis=1), 1)
    # same heights as angle_visualization's fibonacci_sphere: 1/n - 1 ... 1 - 1/n
    np.testing.assert_allclose(np.sort(p[:, 2]), np.linspace(1 / n - 1, 1 - 1 / n, n))


@pytest.fixture(scope="module")
def tri():
    return ia.SphereTriangulation(300)


def test_triangulation_geometry(tri):
    assert tri.n_faces == 2 * 300 - 4
    assert len(tri.edges) == 3 * 300 - 6
    assert tri.face_areas.sum() == pytest.approx(4 * np.pi)
    assert tri.face_areas.std() / tri.face_areas.mean() < 0.1
    a, b, c = (tri.face_vertices[:, i] for i in range(3))
    assert (np.einsum("ij,ij->i", np.cross(b - a, c - a), a + b + c) > 0).all()  # counter-clockwise from outside
    with pytest.raises(ValueError):
        ia.SphereTriangulation(3)


def test_face_index_matches_brute_force(tri):
    v = random_directions(3000) * RNG.uniform(0.1, 5, (3000, 1))
    idx = tri.face_index(v, block_size=700)
    inv = np.linalg.inv(tri.face_vertices.transpose(0, 2, 1))
    inside = np.einsum("fij,nj->nfi", inv, v).min(axis=2) >= -1e-12  # barycentric test
    assert (inside.sum(axis=1) == 1).all()
    np.testing.assert_array_equal(idx, inside.argmax(axis=1))
    assert tri.face_index(tri.face_centroids[7]) == 7


def test_histogram(tri):
    v = random_directions(50_000)
    v[:3] = [[0, 0, 0], [np.nan, 0, 1], [np.inf, 0, 0]]
    counts, index = tri.histogram(v, return_index=True)
    assert counts.sum() == len(v) - 3 and (index[:3] == -1).all()
    density = tri.histogram(v, density=True)
    assert np.sum(density * tri.face_areas) == pytest.approx(1)
    assert density.mean() == pytest.approx(1 / (4 * np.pi), rel=0.05)  # uniform directions
    assert tri.histogram(np.zeros((0, 3))).sum() == 0


# Plots ----


@pytest.fixture
def ax():
    fig, ax = plt.subplots()
    yield ax
    plt.close(fig)


def test_sphere_map_paths(ax):
    ia.sphere_map(ax)
    assert ax.get_aspect() == 1.0 and ax.get_xlim() == pytest.approx((-2.16, 2.16))
    # a path crossing near -z jumps across the map: broken by NaN
    v = ia.latitude_longitude_to_cartesian([-80, -85, -85, -80], [80, 89, -89, -100], degrees=True)
    (line,) = ia.plot_sphere_map(v, ax=ax)
    assert np.isnan(line.get_xydata()).any()
    (line,) = ia.plot_sphere_map(v, ax=ax, max_jump=None)
    assert not np.isnan(line.get_xydata()).any()
    lines = ia.plot_sphere_map_gradient(random_directions(20), ax=ax, cmap="blend:#B878FF,#4A3066", max_jump=None)
    assert isinstance(lines, LineCollection) and len(lines.get_segments()) == 19
    assert len(ia.scatter_sphere_map(random_directions(5), ax=ax).get_offsets()) == 5


def test_spherical_histogram_plots(tri, ax):
    values = tri.histogram(random_directions(5000), density=True)
    coll = ia.plot_spherical_histogram(tri, values, ax=ax, colorbar=False)
    assert isinstance(coll, PolyCollection)
    assert len(coll.get_paths()) == tri.n_faces - 1  # the face containing -z is left out
    assert _contains_south_pole(tri.face_vertices).sum() == 1
    with pytest.raises(ValueError, match="one value per face"):
        ia.plot_spherical_histogram(tri, values[:-1], ax=ax)
    fig = plt.figure()
    ax3 = fig.add_subplot(projection="3d")
    ia.plot_spherical_histogram(tri, values, ax=ax3, kind="3d")
    assert ax3.get_box_aspect() is not None
    plt.close(fig)


def test_3d_helpers():
    fig = plt.figure()
    ax3 = fig.add_subplot(projection="3d")
    ia.plot_sphere_3d(ax=ax3, alpha=0.1)
    assert len(ia.plot_xyz_3d(ax=ax3)) == 3
    assert len(ia.plot_xyz_3d(ax=ax3, arrows=True, length=2)) == 3
    ia.plot_arrow_3d([0, 0, 3], ax=ax3)
    assert ax3.get_zlim()[1] >= 3
    ia.plot_gradient(random_directions(10), ax=ax3, cmap="viridis")
    out = ia.plot_quaternion_3d([np.cos(np.pi / 12), 0, 0, np.sin(np.pi / 12)], ax=ax3)
    assert out["angle"] == pytest.approx(np.pi / 6)
    assert set(ia.plot_quaternion_3d([0, 1, 0, 0], ax=ax3)) == {"arrow"}
    with pytest.raises(ValueError):
        ia.plot_quaternion_3d([0.5, 0.5, 0, 0], ax=ax3)
    ia.set_axes_equal_3d(ax3)
    spans = [np.ptp(lim) for lim in (ax3.get_xlim(), ax3.get_ylim(), ax3.get_zlim())]
    assert spans == pytest.approx([spans[0]] * 3)
    fig.canvas.draw()  # the 3D arrows render
    plt.close(fig)
    fig, ax2 = plt.subplots()
    with pytest.raises(ValueError, match="3D axis"):
        ia.plot_sphere_3d(ax=ax2)
    assert isinstance(ia.plot_gradient(np.c_[np.arange(5), np.arange(5)], ax=ax2, cmap="magma"), LineCollection)
    plt.close(fig)


def test_get_cmap():
    blend = _get_cmap("blend:#000000,#ffffff")
    np.testing.assert_allclose(blend(0.0)[:3], 0)
    np.testing.assert_allclose(blend(1.0)[:3], 1)
    assert _get_cmap(["red", "blue"])(0.0)[0] == pytest.approx(1)
    assert _get_cmap("viridis").name == "viridis"


# Shared reference (scripts/make_sphere_reference.py), also used by the R tests ----

FIXTURES = Path(__file__).resolve().parents[2] / "R" / "tests" / "testthat" / "fixtures"


@pytest.mark.skipif(not (FIXTURES / "sphere_reference_faces.csv.gz").is_file(), reason="reference files not found")
def test_shared_reference(tri):
    d = pd.read_csv(FIXTURES / "sphere_reference_directions.csv.gz")
    v = d[["x", "y", "z"]].to_numpy()
    np.testing.assert_allclose(ia.laea_project(v), d[["map_x", "map_y"]], atol=1e-12)
    lat, lon = ia.cartesian_to_latitude_longitude(v, degrees=True)
    np.testing.assert_allclose(lat, d.latitude, atol=1e-10)
    np.testing.assert_allclose(lon, d.longitude, atol=1e-10)
    faces_sorted = np.sort(tri.faces, axis=1) + 1
    np.testing.assert_array_equal(faces_sorted[tri.face_index(v)], d[["face_v1", "face_v2", "face_v3"]])
    f = pd.read_csv(FIXTURES / "sphere_reference_faces.csv.gz")
    order = np.lexsort(faces_sorted.T[::-1])
    np.testing.assert_array_equal(faces_sorted[order], f[["v1", "v2", "v3"]])
    np.testing.assert_allclose(tri.face_areas[order], f.area, atol=1e-12)
    h = pd.read_csv(FIXTURES / "sphere_reference_heading.csv.gz")
    Q = h[["qw", "qx", "qy", "qz"]].to_numpy()
    np.testing.assert_allclose(ia.heading_vector(Q), h[["hx", "hy", "hz"]], atol=1e-12)
    np.testing.assert_allclose(ia.heading_vector(Q, first_sample_azimuth_zero=True), h[["h0x", "h0y", "h0z"]], atol=1e-12)
