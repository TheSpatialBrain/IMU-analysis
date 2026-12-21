# Tilt estimation

## 1. Glossary and abbreviations

- **IMU (Inertial Measurement Unit):** A sensor package that measures motion: a 3-axis accelerometer and a 3-axis gyroscope, often with a 3-axis magnetometer.
- **MARG (Magnetic, Angular Rate and Gravity):** An IMU with a magnetometer (9 axes).
- **AHRS (Attitude and Heading Reference System):** The algorithm (or the system running it) that combines the measurements of an IMU into an estimate of its orientation. An **AHRS filter** is such an algorithm.
- **Tilt, or attitude:** The orientation of the IMU relative to gravity, i.e. which way is "up" in the IMU's axes. It has 2 degrees of freedom (e.g. roll and pitch).
- **Heading, or azimuth (yaw):** The rotation of the IMU about the vertical axis. It has 1 degree of freedom.
- **Absolute orientation:** Tilt and heading together: the full orientation of the IMU relative to an Earth-fixed reference frame (3 degrees of freedom).
- **Quaternion:** A set of four numbers $`(w, x, y, z)`$ that represents a rotation (section 6). All the filters of this repository return one unit quaternion per sample.
- **RF (Reference Frame):** A coordinate system (origin and three orthogonal axes). Here, the **sensor RF** is attached to the IMU (or, after remapping, to the head; see [`3_reading_IMU_data.md`](3_reading_IMU_data.md#3-coordinate-frame-transformations)), and the **Earth RF** is fixed, with its $`z`$ axis vertical.

> [!NOTE]
> "Attitude" sometimes means the full orientation, e.g. in aeronautics. In this repository, as in [Fayat et al., 2021](https://doi.org/10.3390/s21186318), it means the tilt only: the orientation relative to gravity.

---

## 2. What each sensor measures

### 2.1 Gyroscope

The gyroscope measures the **angular velocity** $`\boldsymbol{\omega} = (\omega_x, \omega_y, \omega_z)`$ of the IMU, about its own axes, in $`\text{deg/s}`$ or $`\text{rad/s}`$. Integrating it over time gives how the orientation **changes**, starting from a known orientation. It is precise over short periods and is not affected by linear accelerations, but every error is integrated too: noise accumulates, and an uncorrected offset makes the estimate **drift** without bound. For example, an offset of $`1\,\text{deg/s}`$ gives an error of $`60^\circ`$ after one minute. Subtracting the offsets ([`4_computing_offsets.md`](4_computing_offsets.md)) reduces the drift, but does not remove it.

### 2.2 Accelerometer

The accelerometer measures the **specific force**: the acceleration of the IMU minus the gravitational acceleration, expressed in its own axes. At rest, it therefore reads $`1\,g`$ pointing **up** ($`+1\,g`$ along $`z`$ for a level IMU), and its direction gives the tilt directly, without drift. When the IMU moves, the accelerometer also measures its **linear acceleration**, which adds to the gravitational component and makes the direction of the measured vector a poor estimate of the vertical. Head movements of rodents easily reach linear accelerations of the order of $`1\,g`$.

### 2.3 Magnetometer

When present, the magnetometer measures the Earth's magnetic field, which gives a horizontal reference: the magnetic north, hence the heading. It is easily disturbed by nearby metal, electrical currents and electronics (including the IMU's own), which is often the case in experimental setups. The filters used in this repository do not use it.

---

## 3. From IMU to AHRS: sensor fusion

The gyroscope and the accelerometer fail in complementary ways:

| | Gyroscope | Accelerometer |
|---|---|---|
| Measures | changes of orientation | direction of gravity (+ linear acceleration) |
| Short term | precise | corrupted by linear accelerations |
| Long term | drifts | no drift |
| Gives | tilt and heading changes | tilt only |

An **AHRS filter** combines them, at each sample, in two steps:

1. **Prediction:** integrate the gyroscope over one sampling period, starting from the previous estimate.
2. **Correction:** move the predicted orientation towards the one indicated by the accelerometer (and the magnetometer, if used), by an amount set by the filter's parameters.

The parameters of the filter set the balance between the two sensors. Trusting the gyroscope more gives a smoother estimate, insensitive to linear accelerations, but corrects its drift more slowly. Trusting the accelerometer more corrects the drift quickly, but lets linear accelerations tilt the estimate. The right balance depends on the movements studied and on the quality of the sensors. [Fayat et al., 2021](https://doi.org/10.3390/s21186318) compared filters and parameters for head-mounted IMUs in rodents.

Filters that use a gyroscope and an accelerometer only are called **IMU** (6-axis) versions; those that also use a magnetometer are called **MARG** (9-axis) versions.

---

## 4. Tilt versus absolute orientation

An orientation has three degrees of freedom. Gravity constrains only two of them: knowing which way is up does not tell which way the IMU is facing. So:

- **Tilt** (2 degrees of freedom) is observable with an accelerometer: an IMU (6-axis) filter can estimate it, and correct the drift of the gyroscope on it.
- **Heading** (1 degree of freedom) is not observable with an accelerometer: a rotation about the vertical leaves the direction of gravity unchanged. With a gyroscope and an accelerometer only, the heading comes from the integration of the gyroscope alone. Its starting value is arbitrary, and it drifts. Estimating an **absolute orientation** requires a horizontal reference: a magnetometer (MARG filters) or an external measurement, such as video tracking.

The filters of this repository are IMU (6-axis) filters. They return a full quaternion at each sample, but only its tilt component is anchored to a physical reference. In practice:

- **Use the tilt.** The direction of gravity in the axes of the IMU (or the head), given by `gravity_in_sensor_frame()`, is the reliable output of the filters:

  $$\mathbf{g}_\text{sensor} = R(q)^\mathsf{T}\,(0, 0, 1)^\mathsf{T} = \begin{pmatrix} 2(xz - wy) \\ 2(wx + yz) \\ 1 - 2(x^2 + y^2) \end{pmatrix}$$

  where $`R(q)`$ is the rotation matrix of the quaternion $`q = (w, x, y, z)`$. It is a unit vector, i.e. a point on the unit sphere ([`1_math_framework.md`](1_math_framework.md#4-forward-and-inverse-pitch-roll-kinematics) gives the pitch and roll angles of such a vector).
- **Use heading changes over short periods only.** Changes of heading over a few seconds are usable, e.g. the rotation of the head about the vertical during a movement, but the absolute heading, and its changes over minutes, are not.
- **Expect jumps of heading at the start.** At the start of a recording, the filter may change its heading abruptly, without any change of tilt. In the example of the walkthroughs, the quaternion rotates by about $`100^\circ`$ about the vertical between the second and third samples, while the direction of gravity changes by less than $`7^\circ`$.

---

## 5. Main types of AHRS filters

### 5.1 Complementary filters (Mahony)

A complementary filter combines the high-frequency content of the gyroscope with the low-frequency content of the accelerometer. The **Mahony filter** ([Mahony et al., 2008](https://doi.org/10.1109/TAC.2008.923738)) is a nonlinear complementary filter on rotations. It computes the error between the measured and the predicted directions of gravity, and feeds it back to the gyroscope's angular velocity through a proportional-integral (PI) controller:

- the **proportional** gain $`k_P`$ sets how fast the estimate converges to the accelerometer;
- the **integral** gain $`k_I`$ accumulates the error over time, which estimates the **offset of the gyroscope**: `mahony(..., return_bias = TRUE)` returns this estimate at each sample.

### 5.2 Gradient-descent filters (Madgwick)

The **Madgwick filter** ([Madgwick et al., 2011](https://doi.org/10.1109/ICORR.2011.5975346)) integrates the gyroscope, then takes one step of gradient descent that reduces the mismatch between the measured and the predicted directions of gravity. Its single parameter, the gain $`\beta`$, sets the size of this step, i.e. the weight of the accelerometer. It is simple and fast, and widely used on embedded devices.

### 5.3 Kalman filters (EKF)

A **Kalman filter** keeps track of the uncertainty of its estimate (a covariance matrix) along with the estimate itself, and weighs the prediction and the measurement by their respective uncertainties at each sample. The orientation model is nonlinear, so the **Extended Kalman Filter (EKF)** linearizes it around the current estimate ([Sabatini, 2011](https://doi.org/10.3390/s111009182)). In the EKF of this repository (ported from the `ahrs` package), the state is the quaternion, the gyroscope drives the prediction and the normalized accelerometer is the measurement. Its parameters are noise variances: `var_gyr` (process noise, the uncertainty added by each prediction) and `var_acc` (measurement noise, the uncertainty of the accelerometer). A smaller `var_acc` gives more weight to the accelerometer.

Other members of the family include the **Unscented Kalman Filter** (UKF), which avoids the linearization, and the **error-state (multiplicative) EKF**, which estimates a small rotation error instead of the quaternion itself and is standard in navigation ([Solà, 2017](https://arxiv.org/abs/1711.02508)).

### 5.4 Comparison

| Filter | Principle | Parameters | Gyroscope offset | Cost |
|---|---|---|---|---|
| Mahony | complementary, PI feedback | $`k_P`$, $`k_I`$ | estimated ($`k_I > 0`$) | low |
| Madgwick | gradient descent | $`\beta`$ (`gain`) | not estimated | low |
| EKF | Kalman filter, linearized | `var_gyr`, `var_acc` | not estimated (here) | higher (matrix operations at each sample) |

All three are available in the Python package (`imu_analysis.ahrs`, accelerated with Numba) and in the R package (C++ through Rcpp), with the same results: see the walkthroughs `4_running_ahrs_filters` in `analysis/python/notebooks/` and `analysis/R/markdowns/`. They take the gyroscope in $`\text{rad/s}`$ and the accelerometer in any unit (only its direction is used).

---

## 6. Quaternions

### 6.1 Representing an orientation

An orientation is a rotation from one reference frame to another. It can be represented in several ways:

| Representation | Numbers | Drawbacks |
|---|---|---|
| Euler angles (e.g. roll, pitch, yaw) | 3 | 12 possible orders of rotation; **singular** configurations (gimbal lock: at a pitch of $`\pm 90^\circ`$, roll and yaw describe the same rotation); angles wrap around at $`\pm 180^\circ`$ |
| Rotation matrix | 9 | 6 constraints (orthonormal columns), which numerical errors break and which are costly to restore |
| Axis and angle | 4 (or 3) | composing two rotations is not straightforward |
| **Unit quaternion** | **4** | **1 constraint** (unit norm); each rotation has two quaternions, $`q`$ and $`-q`$ |

### 6.2 Definition

A quaternion is a number with one real and three imaginary parts:

$$q = w + x\,\mathbf{i} + y\,\mathbf{j} + z\,\mathbf{k}, \qquad \mathbf{i}^2 = \mathbf{j}^2 = \mathbf{k}^2 = \mathbf{i}\mathbf{j}\mathbf{k} = -1$$

written here $`q = (w, x, y, z)`$, with $`w`$ the real (scalar) part and $`(x, y, z)`$ the imaginary (vector) part. Quaternions are multiplied with the Hamilton product ($`\otimes`$), which, like the product of matrices, is not commutative.

A rotation by an angle $`\theta`$ about a unit axis $`\mathbf{u}`$ is represented by the **unit quaternion**

$$q = \left(\cos\frac{\theta}{2},\; \mathbf{u}\,\sin\frac{\theta}{2}\right), \qquad \|q\| = \sqrt{w^2 + x^2 + y^2 + z^2} = 1$$

For example, the identity is $`(1, 0, 0, 0)`$, and a rotation of $`90^\circ`$ about $`z`$ is $`(\cos 45^\circ, 0, 0, \sin 45^\circ) \approx (0.707, 0, 0, 0.707)`$. The quaternions $`q`$ and $`-q`$ represent the same rotation (a rotation by $`\theta + 360^\circ`$): the sign of a quaternion can flip between two estimates without any change of orientation.

The main operations are:

- **Rotating a vector** $`\mathbf{v}`$: $`(0, \mathbf{v}') = q \otimes (0, \mathbf{v}) \otimes q^*`$, where $`q^* = (w, -x, -y, -z)`$ is the conjugate (the inverse rotation for a unit quaternion). Equivalently, $`\mathbf{v}' = R(q)\,\mathbf{v}`$ with the rotation matrix $`R(q)`$, whose entries are second-degree polynomials of $`w, x, y, z`$ (see the expression of $`\mathbf{g}_\text{sensor}`$ in section 4).
- **Composing rotations**: rotating by $`q_1`$, then by $`q_2`$, is the rotation $`q_2 \otimes q_1`$.

### 6.3 Why filters manipulate quaternions

- **No singularity.** Unlike Euler angles, quaternions represent every orientation smoothly: the filters never meet a gimbal lock, whatever the movements of the head.
- **Compact and easy to keep valid.** Four numbers with one constraint. Rounding errors are corrected by dividing by the norm, whereas a rotation matrix must be re-orthonormalized.
- **Simple integration of the gyroscope.** The rate of change of the quaternion is a **linear** function of the quaternion:

  $$\dot{q} = \frac{1}{2}\, q \otimes (0, \boldsymbol{\omega})$$

  so that one prediction step over a sampling period $`\Delta t`$ is a $`4 \times 4`$ matrix product followed by a normalization:

  $$q_t \approx \left(I_4 + \frac{\Delta t}{2}\,\Omega(\boldsymbol{\omega}_t)\right) q_{t-1}$$

  where $`\Omega(\boldsymbol{\omega})`$ is a $`4 \times 4`$ matrix made of the components of $`\boldsymbol{\omega}`$. This is the prediction step of the filters of this repository.
- **Cheap.** Composing two rotations takes 16 multiplications with quaternions, against 27 with $`3 \times 3`$ matrices. The predicted gravity, $`R(q)^\mathsf{T}(0, 0, 1)^\mathsf{T}`$, and its derivatives with respect to $`q`$ (needed by the gradient descent of the Madgwick filter and by the linearization of the EKF) are low-degree polynomials of $`w, x, y, z`$.

### 6.4 Conventions in this repository

- **Order:** quaternions are stored as $`(w, x, y, z)`$, scalar first, as in the `ahrs` package. Other software uses $`(x, y, z, w)`$, e.g. SciPy's `Rotation.from_quat()` by default (and DISSeCT, which stores the columns `qx`, `qy`, `qz`, `qw`). Reorder the columns when exchanging quaternions.
- **Direction:** the quaternion of each sample rotates vectors from the sensor RF to the Earth RF; its transpose (inverse) brings the vertical of the Earth RF into the sensor RF, which gives the tilt (section 4).
- **Gravity reference:** the `frame` argument of `ekf()` sets the direction of gravity in the Earth RF, as measured by the accelerometer: $`(0, 0, 1)`$ with `frame = "NED"`, $`(0, 0, -1)`$ with `frame = "ENU"`. For IMUs whose accelerometer reads $`+1\,g`$ along $`z`$ when level and at rest, as here, use `"NED"`.
- **First sample:** all filters start from the orientation given by the first accelerometer sample (`acc2q()`), with a heading of zero, unless an initial quaternion `q0` is given.

---

## 7. References

- Fayat, R., Delgado Betancourt, V., Goyallon, T., Petremann, M., Liaudet, P., Descossy, V., Reveret, L., Dugué, G. P. (2021). Inertial measurement of head tilt in rodents: principles and applications to vestibular research. *Sensors*, 21(18), 6318. [doi:10.3390/s21186318](https://doi.org/10.3390/s21186318)
- Madgwick, S. O. H., Harrison, A. J. L., Vaidyanathan, R. (2011). Estimation of IMU and MARG orientation using a gradient descent algorithm. *IEEE International Conference on Rehabilitation Robotics*. [doi:10.1109/ICORR.2011.5975346](https://doi.org/10.1109/ICORR.2011.5975346)
- Mahony, R., Hamel, T., Pflimlin, J.-M. (2008). Nonlinear complementary filters on the special orthogonal group. *IEEE Transactions on Automatic Control*, 53(5), 1203–1218. [doi:10.1109/TAC.2008.923738](https://doi.org/10.1109/TAC.2008.923738)
- Sabatini, A. M. (2011). Kalman-filter-based orientation determination using inertial/magnetic sensors: observability analysis and performance evaluation. *Sensors*, 11(10), 9182–9206. [doi:10.3390/s111009182](https://doi.org/10.3390/s111009182)
- Solà, J. (2017). Quaternion kinematics for the error-state Kalman filter. [arXiv:1711.02508](https://arxiv.org/abs/1711.02508)
- García, M. *AHRS: Attitude and Heading Reference Systems* (Python package). [ahrs.readthedocs.io](https://ahrs.readthedocs.io)
