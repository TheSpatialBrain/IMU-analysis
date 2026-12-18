# Computing offsets

## Contents
- [1. XXX](#1-xxx)
- [2. YYY](#2-yyy)

Here explain that offset are computed on original IMU axes (not remapped into head RF).
Therefore compute_offsets() calls load_imu with remap = False.

Provide step-by-step explanation of what compute_offset() does.

``` R
fname <- "~/Git/IMU-calibration/data/calibration_data.txt"
offsets <- compute_offsets(fname)
offsets
```

The output is a 2 x 3 matrix containing estimated x, y, z offset values (columns) for accelerometers and gyroscopes (rows). Accelerometer offsets are in g, gyroscope offsets are in deg/s.


``` console
      offset.x    offset.y   offset.z
acc 0.02584859  0.01880474 -0.0287729
gyr 2.67415578 -0.31763037  7.8553424
```

### Graphical output

The function `compute_offsets()` saves a `.pdf` file containing a graphical report of the offset computation process:

<figure align="center">
  <img src="../../../pictures/compute_offsets_graphical_output.png" alt="Graphical output of `compute_offsets()`." height="300" />
  <figcaption><em>Figure 1: Graphical output of compute_offsets(). Shaded areas correspond to detected periods of immobility.</em></figcaption>
</figure>
