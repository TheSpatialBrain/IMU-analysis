# Two-Motor IMU Calibration Protocol

Mathematical model, coordinate frame conventions, rotation kinematics, and target pose generation for calibrating a 3-axis accelerometer on a two-motor rig.

---

## 1. Gravity-Norm Constraint and Sensor Bias Model

### 1.1 Gravity-Norm Equation

In static conditions, an accelerometer only measures gravity, which corresponds to an acceleration vector with a norm of $1 g$. Changing the orientation of a 3-axis accelerometer alters how gravity is distributed across its axes, while the norm of measured acceleration remains $1 g$. Per-axis accelerometer biases (offsets) can be estimated across $K$ static calibration orientations by enforcing the gravity-norm constraint:

$$\left\Vert \mathbf{a}_{\text{meas}, k} - \mathbf{b}_{\text{acc}} \right\Vert_2 \approx 1 \quad \text{for each static pose } k$$

* ```math
  \mathbf{a}_{\text{meas}, k} = (a_{x,k},\, a_{y,k},\, a_{z,k})^T
  ```

* $\mathbf{a}_{\text{meas}, k} = (a_{x,k},\, a_{y,k},\, a_{z,k})^T$: Mean raw 3-axis accelerometer reading in $g$-units during the $k$-th stationary hold. At rest ($\mathbf{a}_{\text{linear}} = \mathbf{0}$), a static additive-bias model gives:

  $$\mathbf{a}_{\text{meas}, k} \approx \mathbf{g}_{\text{IMU}, k} + \mathbf{b}_{\text{acc}} + \boldsymbol{\epsilon}_k$$

  where $\mathbf{g}_{\text{IMU}, k}$ is the gravity vector in the IMU sensor frame at pose $k$, $\mathbf{b}_{\text{acc}} = (b_x, b_y, b_z)^T$ is the constant bias (offset) vector, and $\boldsymbol{\epsilon}_k$ is zero-mean sensor and averaging noise.

* **$\mathbf{b}_{\text{acc}}$:** Constant 3-element accelerometer offset vector. Subtracting $\mathbf{b}_{\text{acc}}$ centers the sphere of static readings back on the origin $(0, 0, 0)$.

* **$\left\Vert \cdot \right\Vert_2$:** Euclidean ($L_2$) norm:

  $$\left\Vert \mathbf{a}_{\text{meas}, k} - \mathbf{b}_{\text{acc}} \right\Vert_2 = \sqrt{(a_{x,k} - b_x)^2 + (a_{y,k} - b_y)^2 + (a_{z,k} - b_z)^2}$$

* **$\approx 1$:** Stationary gravitational acceleration magnitude of $1\,g$. Because the constraint depends only on norm consistency across distinct orientations, exact pose knowledge is not required to fit $\mathbf{b}_{\text{acc}}$, provided the sensor remains stationary during each hold and poses span well-distributed directions across $(x, y, z)$.

---

## 2. Coordinate Frame and Rotation Conventions

### 2.1 Zenith Gravity Convention

For an **upright IMU** (with its $+z$-axis pointing toward the zenith), the gravitational acceleration vector in the IMU sensor frame points upward:

$$\mathbf{g}_{\text{IMU, upright}} = \begin{pmatrix} 0 \\ 0 \\ 1 \end{pmatrix}$$

In a world frame with $+z$ pointing toward the zenith, the reference upward gravity vector is $\mathbf{g}_{\text{world}} = (0, 0, 1)^T$, so at zero rotation ($\theta = 0$, $\phi = 0$) the IMU is upright and $\mathbf{g}_{\text{IMU}} = (0, 0, 1)^T$.

### 2.2 Two-Step Rotation Sequence

Starting from the reference vector $\mathbf{v}_0 = (0, 0, 1)^T$, poses are parameterized by two sequential right-handed rotations:

1. **First (Pitch):** Rotation by $\theta \in \left[-\frac{\pi}{2}, \frac{\pi}{2}\right]$ about the $+y$-axis, $R_y(\theta)$.
2. **Second (Roll):** Rotation by $\phi \in [-\pi, \pi]$ about the $+x$-axis, $R_x(\phi)$.

Because $\theta \in \left[-\frac{\pi}{2}, \frac{\pi}{2}\right]$ gives $\sin\theta \in [-1, 1]$ and $\cos\theta \ge 0$, every point on the unit sphere is reachable. Key vectors along the trajectory are:

* **$\mathbf{v}_0 = (0, 0, 1)^T$:** Initial reference vector before rotation.
* **$\mathbf{v}_1 = R_y(\theta)\mathbf{v}_0$:** Intermediate vector after pitch $\theta$ about $+y$.
* **$\mathbf{p} = R_x(\phi)\mathbf{v}_1 = R_x(\phi)R_y(\theta)\mathbf{v}_0$:** Target unit vector after roll $\phi$ about $+x$.

---

## 3. Forward and Inverse Pitch-Roll Kinematics

### 3.1 Right-Handed Rotation Matrices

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

### 3.2 Forward Transformation from $\mathbf{v}_0 = (0, 0, 1)^T$

Applying pitch $\theta$ followed by roll $\phi$:

$$\mathbf{v}_1 = R_y(\theta)\begin{pmatrix} 0 \\ 0 \\ 1 \end{pmatrix} = \begin{pmatrix} \sin\theta \\ 0 \\ \cos\theta \end{pmatrix}$$

$$\mathbf{p} = R_x(\phi)\mathbf{v}_1 = \begin{pmatrix} \sin\theta \\ -\cos\theta\sin\phi \\ \cos\theta\cos\phi \end{pmatrix}$$

### 3.3 Inverse Angles for a Target Unit Vector $\mathbf{p} = (x, y, z)^T$

1. **Pitch ($\theta \in \left[-\frac{\pi}{2}, \frac{\pi}{2}\right]$):**

   $$\theta = \arcsin(x)$$

2. **Roll ($\phi \in [-\pi, \pi]$):**

   $$\phi = \begin{cases}
   0 & \text{if } |x| = 1 \quad (\theta = \pm\frac{\pi}{2},\, \cos\theta = 0) \\
   \operatorname{atan2}(-y, z) & \text{if } |x| < 1 \quad (\cos\theta > 0)
   \end{cases}$$

   When $|x| = 1$, the vector lies on the $\pm x$ roll axis, so rotation about $x$ does not move it and $\phi = 0$.

---

## 4. Fibonacci Sphere Pose Sampling

To distribute $N$ static calibration poses approximately uniformly over the unit sphere, index $i \in \{0, 1, \dots, N - 1\}$ with golden angle $\gamma = \pi\left(3 - \sqrt{5}\right)$:

$$z_i = 1 - \frac{2i}{N - 1}, \qquad r_{xy,i} = \sqrt{\max(0,\, 1 - z_i^2)}, \qquad \alpha_i = \gamma\,i$$

$$(x_i, y_i, z_i) = \left(r_{xy,i}\cos\alpha_i,\; r_{xy,i}\sin\alpha_i,\; z_i\right)$$

For $N = 1$, the single pose is $(0, 0, 1)^T$.
