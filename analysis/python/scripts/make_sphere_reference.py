"""Generate the shared reference outputs for the sphere functions (Python and R tests).

Writes, to analysis/R/tests/testthat/fixtures/:

- sphere_reference_directions.csv.gz: 500 directions (random, with various
  norms, plus the poles and axes), their map coordinates (`laea_project`),
  latitude and longitude (degrees), and the face of `SphereTriangulation(300)`
  they fall in, as its three vertex indices (1-based, sorted).
- sphere_reference_faces.csv.gz: the faces of `SphereTriangulation(300)`
  (vertex indices, 1-based, sorted; rows sorted) and their areas.
- sphere_reference_heading.csv.gz: 50 quaternions (w, x, y, z) and their
  `heading_vector()`, without and with `first_sample_azimuth_zero`.

Both the Python tests (tests/test_sphere.py) and the R tests
(analysis/R/tests/testthat/test-sphere.R) compare their functions with these
files. The map projection itself is checked against cartopy in the tests.

Run from analysis/python:

    uv run python scripts/make_sphere_reference.py
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.transform import Rotation

import imu_analysis as ia

FIXTURES = Path(__file__).resolve().parents[2] / "R" / "tests" / "testthat" / "fixtures"


def main() -> None:
    rng = np.random.default_rng(20261222)
    tri = ia.SphereTriangulation(300)
    faces_sorted = np.sort(tri.faces, axis=1) + 1  # 1-based, as in R

    # Directions
    v = rng.normal(size=(490, 3)) * rng.uniform(0.2, 3.0, size=(490, 1))
    special = np.array([[0, 0, 1], [0, 0, -1], [1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0],
                        [1, 1, 1], [-2, 0.5, -1], [0, 0, 0.3], [0.1, -0.2, -3]], dtype=float)
    v = np.vstack([special, v])
    xy = ia.laea_project(v)
    lat, lon = ia.cartesian_to_latitude_longitude(v, degrees=True)
    face = tri.face_index(v)
    directions = pd.DataFrame({
        "x": v[:, 0], "y": v[:, 1], "z": v[:, 2],
        "map_x": xy[:, 0], "map_y": xy[:, 1],
        "latitude": lat, "longitude": lon,
        "face_v1": faces_sorted[face, 0], "face_v2": faces_sorted[face, 1], "face_v3": faces_sorted[face, 2],
    })

    # Faces
    order = np.lexsort(faces_sorted.T[::-1])
    faces = pd.DataFrame({"v1": faces_sorted[order, 0], "v2": faces_sorted[order, 1],
                          "v3": faces_sorted[order, 2], "area": tri.face_areas[order]})

    # Heading
    Q = Rotation.random(50, random_state=7).as_quat()[:, [3, 0, 1, 2]]  # (w, x, y, z)
    H = ia.heading_vector(Q)
    H0 = ia.heading_vector(Q, first_sample_azimuth_zero=True)
    heading = pd.DataFrame(np.column_stack([Q, H, H0]),
                           columns=["qw", "qx", "qy", "qz", "hx", "hy", "hz", "h0x", "h0y", "h0z"])

    FIXTURES.mkdir(parents=True, exist_ok=True)
    for name, df in (("directions", directions), ("faces", faces), ("heading", heading)):
        path = FIXTURES / f"sphere_reference_{name}.csv.gz"
        df.to_csv(path, index=False, float_format="%.17g")
        print(f"{path.name}: {len(df)} rows")


if __name__ == "__main__":
    main()
