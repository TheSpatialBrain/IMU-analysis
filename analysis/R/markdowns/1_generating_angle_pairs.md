# Two-motor IMU calibration: generating pitch-roll angle pairs

## Contents
- [1. Overview](#1-setup-overview)
- [2. Generate a series of pitch-roll angle pairs](#2-generate-a-series-of-pitch-roll-angle-pairs)

---

## 1. Setup overview

The goal is to drives a **two-motor rig** to orient an **inertial measurement unit (IMU)** across a sequence of static tilt poses so accelerometer offsets (and optionally axis stretch factors) can be estimated from stationary holds.

For the full mathematical framework, see [`math_framework.md`](../../docs/math_framework.md).

---

## 2. Generate a series of pitch-roll angle pairs

Generate a series of `n` target positions and corresponding pitch-roll angle pairs:

``` R
n <- 10  # Number of positions
poses <- generate_pitch_roll_poses(n)
poses
```

The result is a N x 7 matrix of target sphere coordinates and pitch-roll angles:

``` console
                  x          y          z   theta_rad    phi_rad  theta_deg    phi_deg
pose_1   0.00000000  0.0000000  1.0000000  0.00000000  0.0000000   0.000000    0.00000
pose_2  -0.46346536  0.4245722  0.7777778 -0.48190195 -0.4996735 -27.610948  -28.62918
pose_3   0.07269269 -0.8282957  0.5555556  0.07275686  0.9799919   4.168661   56.14940
pose_4   0.57364166  0.7482140  0.3333333  0.61094486 -1.1516864  35.004562  -65.98677
pose_5  -0.97861613 -0.1731034  0.1111111 -1.36362239  1.0001526 -78.129808   57.30453
pose_6   0.83853075 -0.5334046 -0.1111111  0.99458101  1.7761650  56.985294  101.76676
pose_7  -0.24475729  0.9104849 -0.3333333 -0.24726936 -1.9217462 -14.167491 -110.10795
pose_8  -0.38323471 -0.7378951 -0.5555556 -0.39329585  2.2161460 -22.534192  126.97581
pose_9   0.59040041  0.2156133 -0.7777778  0.63155485 -2.8711664  36.185427 -164.50572
pose_10  0.00000000  0.0000000 -1.0000000  0.00000000 -3.1415927   0.000000 -180.00000
```

Display targets on the unit sphere:

``` R
rgl::close3d()
plot_fibonacci_sphere(n,show_labels = TRUE)
```

Inspect the pitch-roll rotation sequence for a given pose:

``` R
rgl::close3d()
plot_pitch_roll_sequence(poses[4,c("x","y","z")])
```