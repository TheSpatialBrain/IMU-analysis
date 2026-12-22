# Visualizing orientations on the sphere

The attitude filters of walkthrough 4 give, at each sample, **directions**: the gravitational acceleration in the axes of the IMU (which gives the tilt of the head), or the direction the head points to. A direction is a point on the unit sphere, and this walkthrough shows three ways of looking at many of them:

1. **sphere maps**: the sphere flattened into a disc, to follow a path (section 2);
2. **spherical histograms**: how much time is spent in each direction (section 3);
3. **3D views** (section 4).

It follows the Python notebook `analysis/python/notebooks/5_visualizing_orientations.ipynb`, with the same data; both packages give the same projections, triangulations and histograms. The functions are adapted from [angle_visualization](https://github.com/rfayat/angle_visualization) and [DISSeCT](https://github.com/rfayat/DISSeCT), by Romain Fayat (see `analysis/python/THIRD_PARTY_LICENSES.md`). The maps use base graphics; the 3D views use base graphics (static, `persp()`) or, if the [rgl](https://cran.r-project.org/package=rgl) package is installed, interactive rgl windows.

---

## 1. Attitude of the example recording

The example recording of walkthrough 4 (10 min of a freely moving rat, signals already corrected and in the head frame), with the EKF and the settings of walkthrough 4:

- `G`: the gravitational acceleration in the axes of the IMU, `gravity_in_sensor_frame()`: the direction of "up" in the axes of the IMU (at rest, the accelerometer measures +1 g along the axis that points up);
- `H`: the direction of the IMU's x axis in the Earth frame, `heading_vector()`: with x pointing forward, where the head points to. Without a magnetometer its azimuth (rotation around the vertical) is relative and drifts.

```R
library(imuAnalysis)
fname <- "~/Git/IMU-analysis/data/example_imu.csv"  # adapt to the folder of your clone
sr <- 300  # sampling rate, Hz
df <- read.csv(fname)
gyr <- as.matrix(df[c("gx", "gy", "gz")]) * pi / 180  # in rad/s
acc <- as.matrix(df[c("ax", "ay", "az")])             # in g
Q <- ekf(gyr, acc, frequency = sr, frame = "NED", var_acc = 2e-3, var_gyr = 0.75)
G <- gravity_in_sensor_frame(Q)  # gravitational acceleration in the IMU axes
H <- heading_vector(Q)           # direction of the IMU's x axis in the Earth frame
cat(nrow(G), "samples,", nrow(G) / sr / 60, "min\n")
```

``` console
180000 samples, 10 min
```

---

## 2. Sphere maps

`sphere_map()` starts a plot of the unit sphere seen from above +z, flattened with the **Lambert azimuthal equal-area projection** (`laea_project()`):

- +z is at the centre, the equator (the xy plane) on the circle of radius $`\sqrt{2}`$, and −z on the outer circle (radius 2): −z cannot be drawn as a point, as it is the whole outline;
- the labels show where the x and y axes cross the equator; the grid shows latitudes 45°, 0° and −45°;
- equal areas on the sphere have equal areas on the map, so densities can be compared across the map (section 3).

`plot_sphere_map()` then draws a path of directions, and `plot_sphere_map_gradient()` colors it from start to end. Here, 2 s of the recording: the head pitched so that its −x axis points up (gravity far from the centre, towards −x), while the heading (aligned on azimuth 0 at the start with `first_sample_azimuth_zero = TRUE`) points steeply down.

```R
window <- (86 * sr + 1):(88 * sr)  # 2 s
H_window <- heading_vector(Q[window, ], first_sample_azimuth_zero = TRUE)

par(mfrow = c(1, 2), mar = c(1, 1, 2, 1))
sphere_map(main = "Gravity (tilt) and heading")
plot_sphere_map(G[window, ], col = "#7b52ae", lwd = 2)
plot_sphere_map(H_window, col = "#D55E00", lwd = 2)
legend("bottomleft", c("gravity (tilt)", "heading"), col = c("#7b52ae", "#D55E00"), lwd = 2, bty = "n", cex = 0.8)

sphere_map(main = "From light (start) to dark (end)")
plot_sphere_map_gradient(G[window, ], palette = c("#B878FF", "#4A3066"), lwd = 2)
plot_sphere_map_gradient(H_window, palette = c("#FF7000", "#723100"), lwd = 2)
```

<figure>
  <img src="../../../pictures/sphere_map_example.png" alt="Sphere maps of the gravitational acceleration and of the heading over 2 s." width="800" />
  <figcaption><em>Figure 1: 2 s of the example recording on sphere maps: gravitational acceleration in the IMU axes (purple) and heading (orange), in one color (left) or from start to end (right).</em></figcaption>
</figure>

A path passing close to −z jumps across the map (from one side of the outline to the other): `plot_sphere_map()` breaks the line where consecutive points are more than `max_jump` apart on the map (1 by default, the disc having radius 2), instead of drawing a line across the disc. `scatter_sphere_map()` draws points.

---

## 3. Spherical histograms

`sphere_triangulation(n_points)` divides the sphere into about `2 * n_points` triangles of nearly equal areas (vertices on a Fibonacci lattice), and `sphere_histogram()` counts the directions in each. With `density = TRUE`, the counts are divided by the area of each face and by the number of samples: a probability density per steradian, which integrates to 1 over the sphere (a uniform distribution gives $`1/4\pi \approx 0.08`$ everywhere).

Over the 10 min, the gravity is within 60° of +z about 70 % of the time, and spreads mostly along the x axis: the head pitches much more than it rolls.

```R
tri <- sphere_triangulation(300)
tri
density <- sphere_histogram(tri, G, density = TRUE)

par(mfrow = c(1, 2), mar = c(1, 1, 2, 1))
plot_spherical_histogram(tri, density, palette = hcl.colors(100, "Inferno"),
                         main = "Gravity in the IMU axes (density, 1/sr)")
plot_spherical_histogram(tri, density, kind = "3d", palette = hcl.colors(100, "Inferno"),
                         theta = 30, phi = 40)
plot_xyz_3d(length = 1.4, arrows = TRUE)

mean(angle_between(G, c(0, 0, 1)) < 60)
```

``` console
sphere_triangulation: 300 vertices, 596 faces
[1] 0.69
```

<figure>
  <img src="../../../pictures/spherical_histogram_example.png" alt="Spherical histogram of the gravitational acceleration over 10 min, on a sphere map and in 3D." width="800" />
  <figcaption><em>Figure 2: Direction of the gravitational acceleration in the IMU axes over the 10 min (probability density per steradian), on a sphere map (left) and in 3D (right; x, y, z axes in orange, green, blue).</em></figcaption>
</figure>

The face containing −z cannot be drawn on the map (it surrounds the outline) and is left out; it is drawn in 3D. `sphere_face_index()` gives the face of each sample, e.g. to select the samples of a region.

---

## 4. 3D views

`new_plot_3d()` starts a 3D scene, on which `plot_sphere_3d()`, `plot_xyz_3d()` (axes as lines or arrows), `plot_arrow_3d()`, `plot_faces_3d()`, `plot_quaternion_3d()` and `plot_gradient()` (a path with a color gradient) draw. With `engine = "base"` (default), the scene is a static plot made with `persp()`, which works everywhere (including R Markdown); with `engine = "rgl"`, it is an interactive rgl window, which can be rotated with the mouse (if the rgl package is installed: `install.packages("rgl")`). The functions draw on the current scene, whatever its engine.

```R
par(mfrow = c(1, 2), mar = c(1, 1, 2, 1))
new_plot_3d(theta = 20, phi = 20, main = "Gravity (tilt)")
plot_sphere_3d(col = "grey40", alpha = 0.15, wire = TRUE)
plot_xyz_3d()
plot_gradient(G[window, ], palette = c("#B878FF", "#4A3066"))

new_plot_3d(theta = 20, phi = 20, main = "Heading")
plot_sphere_3d(col = "grey40", alpha = 0.15, wire = TRUE)
plot_xyz_3d()
plot_gradient(H_window, palette = c("#FF7000", "#723100"))

# Interactive version (needs rgl)
new_plot_3d(engine = "rgl")
plot_sphere_3d(col = "grey40", alpha = 0.15)
plot_xyz_3d(arrows = TRUE)
plot_gradient(G[window, ], palette = c("#B878FF", "#4A3066"))
```

<figure>
  <img src="../../../pictures/sphere_3d_example.png" alt="3D views of the gravitational acceleration and of the heading over 2 s." width="800" />
  <figcaption><em>Figure 3: The 2 s of Figure 1 in 3D (base engine).</em></figcaption>
</figure>

---

## 5. Notes

- **Other directions.** Any matrix with 3 columns can be drawn: the non-gravitational acceleration, a magnetometer vector, the axes of the head in the Earth frame. Their norm is ignored.
- **Angles.** `angle_between(u, v)` gives the angle between directions, e.g. the tilt of the head as the angle between `G` and +z.
- **Same results as Python.** `laea_project()`, `sphere_triangulation()`, `sphere_face_index()` and `heading_vector()` give the same results as their Python equivalents (tested against shared reference files); in Python, the histogram is `SphereTriangulation(n).histogram(v)`.
- **From angle_visualization and DISSeCT.** The maps no longer need cartopy, and use a unit sphere instead of cartopy's Earth ellipsoid. DISSeCT's `get_azimuth_estimate()` becomes `heading_vector()`, with quaternions in the order `(w, x, y, z)`, and `get_angle()` becomes `angle_between()`.
