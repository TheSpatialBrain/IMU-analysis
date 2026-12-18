# Two-axis IMU calibration

Mathematical framework, coordinate frame conventions, rotation kinematics, and target pose generation for calibrating a 3-axis accelerometer on a two-motor rig.

## Contents
- [1. Gravity-norm constraint and sensor bias model](#1-gravity-norm-constraint-and-sensor-bias-model)
  - [1.1 Principle](#11-principle)
  - [1.2 Term-by-term breakdown](#12-term-by-term-breakdown)
- [2. Conventions](#2-conventions)
  - [2.1 IMU reference frame](#21-imu-reference-frame)
  - [2.2 Direction of gravitational acceleration](#22-direction-of-gravitational-acceleration)
- [3. Two-step rotation sequence](#3-two-step-rotation-sequence)
- [4. Forward and inverse pitch-roll kinematics](#4-forward-and-inverse-pitch-roll-kinematics)
  - [4.1 Right-handed rotation matrices](#41-right-handed-rotation-matrices)
  - [4.2 Forward transformation from $\mathbf{v}_0 = (0, 0, 1)^T$](#42-forward-transformation-from-mathbfv_0--0-0-1t)
  - [4.3 Inverse angles for a target unit vector $\mathbf{p} = (X, Y, Z)^T$](#43-inverse-angles-for-a-target-unit-vector-mathbfp--x-y-zt)
- [5. Fibonacci sphere pose sampling](#5-fibonacci-sphere-pose-sampling)

---

## 1. Gravity-norm constraint and sensor bias model

### 1.1 Principle

In **static conditions**, an accelerometer **only measures gravity**, which corresponds to an **acceleration vector with a norm of $`1 g`$**. Changing the orientation of a 3-axis accelerometer alters how gravity is distributed across its axes, while the norm of measured acceleration remains $`1 g`$. Per-axis accelerometer biases (offsets) can be estimated across $`K`$ static calibration orientations by enforcing the **gravity-norm constraint**:

$$\left\Vert \mathbf{a}_{\text{meas}, k} - \mathbf{b}_{\text{acc}} \right\Vert_2 \approx 1 \quad \text{for each static pose } k$$

### 1.2 Term-by-term breakdown

* $`\mathbf{a}_{\text{meas}, k} = (a_{x,k}, a_{y,k}, a_{z,k})^T`$: Mean raw 3-axis accelerometer reading in $`g`$-units during the $`k`$-th stationary hold. At rest ($`\mathbf{a}_{\text{linear}} = \mathbf{0}`$), a static additive-bias model gives:

  $`\mathbf{a}_{\text{meas}, k} \approx \mathbf{g}_{\text{IMU}, k} + \mathbf{b}_{\text{acc}} + \boldsymbol{\epsilon}_k`$

  where $`\mathbf{g}_{\text{IMU}, k}`$ is the gravity vector in the IMU sensor frame at pose $`k`$, $`\mathbf{b}_{\text{acc}} = (b_x, b_y, b_z)^T`$ is the constant bias (offset) vector, and $`\boldsymbol{\epsilon}_k`$ is zero-mean sensor and averaging noise.

* $`\mathbf{b}_{\text{acc}}`$: Constant 3-element accelerometer offset vector. Subtracting $`\mathbf{b}_{\text{acc}}`$ centers the sphere of static readings back on the origin $`(0, 0, 0)`$.

* $`\left\Vert \cdot \right\Vert_2`$: Euclidean ($`L_2`$) norm:

  $`\left\Vert \mathbf{a}_{\text{meas}, k} - \mathbf{b}_{\text{acc}} \right\Vert_2 = \sqrt{(a_{x,k} - b_x)^2 + (a_{y,k} - b_y)^2 + (a_{z,k} - b_z)^2}`$

* $`\approx 1`$: Stationary gravitational acceleration magnitude of $`1 g`$.

> [!NOTE]
> Because the constraint depends only on norm consistency across distinct orientations, exact pose knowledge is not required to fit $`\mathbf{b}_{\text{acc}}`$, provided the sensor remains stationary during each hold and poses span well-distributed directions across $`(x, y, z)`$.

---

## 2. Conventions

### 2.2 IMU reference frame

All acceleration vectors and rotations are expressed in a [right-handed reference frame](https://en.wikipedia.org/wiki/Right-hand_rule) ($`\mathbf{x} \times \mathbf{y} = \mathbf{z}`$). By the right-hand rule, a positive rotation about any axis ($`+x`$, $`+y`$, or $`+z`$) corresponds to a **counter-clockwise** rotation when looking toward the origin along that positive axis.

### 2.3 Direction of gravitational acceleration

For an **upright IMU** (with its $`+z`$-axis pointing toward the zenith), the **gravitational acceleration vector in the IMU frame** ($`\mathbf{g}_\text{IMU}`$) points upward:

  $`\mathbf{g}_{\text{IMU, upright}} = \begin{pmatrix} 0 \\ 0 \\ 1 \end{pmatrix}`$

---

## 3. Two-step rotation sequence

**Any given IMU orientation relative to gravity (tilt) is entirely described by a unique orientation of $`\mathbf{g}_\text{IMU}`$**, i.e., by a unique position on a sphere of radius $`1 g`$ (unit sphere). The principle of the calibration process is to visit $`K`$ tilt positions sequentially. Any tilt position $`\mathbf{g}_\text{IMU, k}`$ can be reached by rotating the IMU sequentially (pitch then roll) from the initial reference orientation $`\mathbf{g}_{\text{IMU, upright}} = (0, 0, 1)^T`$.

Starting from this reference orientation, poses are parameterized by two sequential right-handed rotations:

1. Pitch rotation by $`\theta \in \left[-\frac{\pi}{2}, \frac{\pi}{2}\right]`$ about the $`+y`$-axis, $`R_y(\theta)`$.
2. Roll rotation by $`\phi \in [-\pi, \pi]`$ about the $`+x`$-axis, $`R_x(\phi)`$.

Because $`\theta \in \left[-\frac{\pi}{2}, \frac{\pi}{2}\right]`$ gives $`\sin\theta \in [-1, 1]`$ and $`\cos\theta \ge 0`$, every point on the unit sphere is reachable. Key vectors along the trajectory are:

* $`\mathbf{v}_0 = \mathbf{g}_{\text{IMU, upright}} = (0, 0, 1)^T`$: Initial reference vector before rotation.
* $`\mathbf{v}_1 = R_y(\theta)\mathbf{v}_0`$: Intermediate vector after pitch $`\theta`$ about $`+y`$.
* $`\mathbf{p} = R_x(\phi)\mathbf{v}_1 = R_x(\phi)R_y(\theta)\mathbf{v}_0`$: Target unit vector after roll $`\phi`$ about $`+x`$.

<figure align="center">
  <img src="../pictures/pitch_roll_example.png" alt="Pitch and roll rotation on the unit sphere" width="400" />
  <figcaption><em>Two-step pitch and roll rotation on the unit sphere; generated using <code>plot_pitch_roll_sequence(c(0.5,0.5,0.5),plot=T)</code>.</em></figcaption>
</figure>

---

## 4. Forward and inverse pitch-roll kinematics

### 4.1 Right-handed rotation matrices

$$R_y(\theta) = \begin{pmatrix}
\cos\theta & 0 & \sin\theta \\
0 & 1 & 0 \\
-\sin\theta & 0 & \cos\theta
\end{pmatrix}, \qquad
R_x(\phi) = \begin{pmatrix}
1 & 0 & 0 \\
0 & \cos\phi & -\sin\phi \\
0 & \sin\phi & \cos\phi
\end{pmatrix}$$

### 4.2 Forward transformation from $`\mathbf{v}_0 = (0, 0, 1)^T`$

Applying pitch $`\theta`$ followed by roll $`\phi`$:

$$\mathbf{v}_1 = R_y(\theta)\begin{pmatrix} 0 \\ 0 \\ 1 \end{pmatrix} = \begin{pmatrix} \sin\theta \\ 0 \\ \cos\theta \end{pmatrix}$$

$$\mathbf{p} = R_x(\phi)\mathbf{v}_1 = \begin{pmatrix} \sin\theta \\ -\cos\theta\sin\phi \\ \cos\theta\cos\phi \end{pmatrix}$$

### 4.3 Inverse angles for a target unit vector $`\mathbf{p} = (x, y, z)^T`$

* **Pitch** ($`\theta \in \left[-\frac{\pi}{2}, \frac{\pi}{2}\right]`$):

$$\theta = \arcsin(x)$$

* **Roll** ($`\phi \in [-\pi, \pi]`$):

$$\phi = \begin{cases}
0 & \text{if } |x| = 1 \quad (\theta = \pm\frac{\pi}{2}, \cos\theta = 0) \\
\mathrm{atan2}(-y, z) & \text{if } |x| < 1 \quad (\cos\theta > 0)
\end{cases}$$

   When $`|x| = 1`$, the vector lies on the $`\pm x`$ roll axis, so rotation about $`x`$ does not move it and $`\phi = 0`$.

---

## 5. Fibonacci sphere pose sampling

To distribute $`N`$ static calibration poses approximately uniformly over the unit sphere, index $`i \in \{0, 1, \dots, N - 1\}`$ with golden angle $`\gamma = \pi\left(3 - \sqrt{5}\right)`$:

$$z_i = 1 - \frac{2i}{N - 1}, \qquad r_{xy,i} = \sqrt{\max(0,\, 1 - z_i^2)}, \qquad \alpha_i = \gamma\,i$$

$$(x_i, y_i, z_i) = \left(r_{xy,i}\cos\alpha_i,\; r_{xy,i}\sin\alpha_i,\; z_i\right)$$

For $`N = 1`$, the single pose is $`(0, 0, 1)^T`$.
