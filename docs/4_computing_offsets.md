# Computing offsets

Offset are computed using an IMU data file in which the sensor was placed in a series of static orientations. 

> [!IMPORTANT]
> Offsets are calculated for the original axis combination (= without axis inversion). This means that the offset of $`ax`$ (resp. $`ay`$ and $`az`$) applies to the original $`ax`$ axis (resp. $`ay`$ and $`az`$).

> [!NOTE]  
> Magnetometer offsets are currently not computed (magnetometer data are not exploited).

## 1. Gyroscope offsets

For gyroscopes, it is straightforward: offsets are the **mean values per axis during periods of immobility** (where an ideal gyroscope would output zero).

## 2. Accelerometer offsets

* For a full description of the calibration principle and underlying mathematical framework, see [`1_math_framework.md`](./1_math_framework.md).
* For a full description of the two-motor calibration device and how the sequence of IMU poses is determined, see [rig description](../rig/README.md) and [`1_generating_angle_pairs.md`](../analysis/R/markdowns/1_generating_angle_pairs.md) 

For accelerometers, it is a bit more complicated considering that they will always have non-zero values except if perfectly perpendicular to gravity. In this case, we have to use an **optimization process** which **minimizes** the following function:

$$\sum_{i=1}^{n}\bigl| 1-\sqrt { (\bar a_{x,i}-\alpha)² + (\bar a_{y,i}-\beta)² + (\bar a_{z,i}-\gamma)²} \bigr|$$

where $`n`$ is number of immobility periods, $`a_{x,i}`$, $`a_{y,i}`$ and $`a_{z,i}`$ are the average values accelerometer axes over the $`i^{th}`$ immobility period, and $`\alpha`$, $`\beta`$ and $`\gamma`$ are the offsets for $`ax`$, $`ay`$ and $`az`$ respectively.

The optimization procedure can also be performed with multiplicative parameters corresponding to the stretch of each axis (φ, θ and ψ in the equation below).

<img src="https://github.com/teamnbc/HomingTask/blob/main/Analysis/RHoming/documentation/imu/pics/optim_equation_with_stretch.png" width="600">

After applying the offsets, the norm of the acceleration is supposed to be almost equal to 1 in any given tilt orientation:

> [!NOTE]
> The residual fluctuations in the norm of the acceleration (in static conditions) might be due to stretch (if not accounted for) or imperfect axes orthogonality. A final rescaling step when dealing with real imu data (after having applied the offsets) can be envisaged (normalization by a running average) but is a little artificial. The running average window must be large enough so that the rescaling is not affected by the non gravitational component of acceleration (beware : this might not work with passive movements, which are often applied a low frequency).

### Graphical output

The function `compute_offsets()` saves a `.pdf` file containing a graphical report of the offset computation process:

<figure>
  <p><img src="https://github.com/teamnbc/HomingTask/blob/main/Analysis/RHoming/documentation/imu/pics/Offset_data_example.png"
    width="800"
    alt="MPU axes orientation">
  <figcaption><strong>Figure 1</strong>: Graphical report saved by <code>compute_offsets()</code>. The left graph shows the distribution of angular velocity values (expected to peak at minimal values due to the predominance of immobility periods) and the threshold used for detecting immobility (vertical red line). The right graph shows the raw acceleration traces with shaded grey areas representing the selected immobility periods.</figcaption>
</figure>
<br>
<br>