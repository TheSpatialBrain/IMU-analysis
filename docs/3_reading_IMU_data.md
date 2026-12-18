# Reading IMU data

## Contents
- [1. Abbreviations](#1-abbreviations)
- [2. (M)IMU parameters](#2-mimu-parameters)
  - [2.1 About ADC encoding depth](#21-about-adc-encoding-depth)
  - [2.2 Main parameters](#22-main-parameters)
  - [2.3 Importance of header metadata](#23-importance-of-header-metadata)
- [3. Coordinate frame transformations](#3-coordinate-frame-transformations)
  - [3.1 Coordinate and rotation conventions](#31-coordinate-and-rotation-conventions)
  - [3.2 Native sensor axes orientation](#32-native-sensor-axes-orientation)
  - [3.3 Sensor placement in wireless IMU](#33-sensor-placement-in-wireless-imu)
  - [3.4 IMU placement on the head](#34-imu-placement-on-the-head)
  - [3.5 Rotation and axis remapping to the head reference frame](#35-rotation-and-axis-remapping-to-the-head-reference-frame)
- [4. Loading IMU data](#4-loading-imu-data)
  - [4.1 Essential steps](#41-essential-steps)
    - [4.1.1 Scaling raw integer counts to physical units](#411-scaling-raw-integer-counts-to-physical-units)
    - [4.1.2 Frame continuity and gap interpolation](#412-frame-continuity-and-gap-interpolation)
    - [4.1.3 Reference frame remapping](#413-reference-frame-remapping)
  - [4.2 Data file structure](#42-data-file-structure)

## 1. Abbreviations

- **ADC (Analog-to-Digital Converter):** Hardware circuitry that converts continuous analog signals (such as voltages from a thermistor or conditioning stage) into discrete digital counts.
- **CCW / CW (Counter-Clockwise / Clockwise):** Rotational directions defined when viewing a plane from a specified vantage point along the rotation axis.
- **IMU (Inertial Measurement Unit):** An electronic sensor package that measures motion—typically combining a 3-axis accelerometer (linear acceleration) and a 3-axis gyroscope (angular velocity), and often a 3-axis magnetometer (magnetic field).
- **LSB (Least Significant Bit):** The smallest digital step or unit change represented by the lowest-order bit of an ADC output. In scaling equations, raw integer counts are expressed in LSBs before multiplying by the physical scale factor (for example, $g/\text{LSB}$ or $(\text{deg/s})/\text{LSB}$).
- **MIMU vs. IMU:** **IMU** is the general umbrella term for an inertial measurement unit (commonly 6-axis accelerometer + gyroscope, or 9-axis with magnetometer). **MIMU** (**Magnetic and Inertial Measurement Unit**, often called MARG) specifically denotes an IMU that integrates magnetometer/compass measurements alongside accelerometers and gyroscopes to help anchor heading/yaw relative to the geomagnetic field.
- **PCB (Printed Circuit Board):** The board on which the IMU chip and supporting components are mounted.
- **RF (Reference Frame):** A coordinate system (origin and three orthogonal axes, usually right-handed) used to define positions, orientations, accelerations, and rotations. In IMU workflows, you typically track both the **sensor RF** (fixed to the chip/PCB) and an **anatomical/head RF** (fixed to the subject's head).

## 2. (M)IMU parameters

This section covers the specific features of digital (M)IMUs.

### 2.1 About ADC encoding depth

An IMU measures continuous physical quantities (linear acceleration, angular velocity, and magnetic field) and converts them into digital numbers inside the chip. Specifically, the chip's ADCs output **integer counts** rather than floating-point physical units because fixed-width integer registers are fast, compact over serial or wireless links, and directly reflect the hardware's quantization steps. Converting to $g$, $^\circ\text{/s}$, or $\mu\text{T}$ is a post-hoc scaling step that should stay in your analysis code rather than altering the raw archive.

- **Unsigned integers** represent only zero and positive values (for an $n$-bit unsigned value, $0$ to $2^n - 1$). They are natural for strictly non-negative quantities such as counters or raw memory addresses.
- **Signed integers** reserve part of their range for negative values (typically two's complement, spanning $-2^{n-1}$ to $2^{n-1} - 1$), which is essential for bidirectional physical vectors—pushing vs. pulling, clockwise vs. counter-clockwise rotation, or opposing magnetic polarities.
- **In this pipeline:** Raw accelerometer, gyroscope, and magnetometer channels (`I16`, `I14`) are **signed integers**, so preserving sign information during parsing and scaling is mandatory before computing norms, offsets, or coordinate rotations.

### 2.2 Main parameters

- **Full-scale range (often called "gain"):** Sets the maximum physical amplitude the sensor can report without saturating (for example, $\pm 2\,g$ for acceleration, $\pm 1000\,^\circ\text{/s}$ for angular velocity, or $\pm 4800\,\mu\text{T}$ for magnetic field). Think of it as the ruler's span: a wider range avoids clipping during fast head movements or impacts, whereas a narrower range gives finer physical resolution per step during subtle motions.
- **Encoding depth (bit resolution):** Determines how many discrete digital levels are used to slice that full-scale range. An $n$-bit converter creates $2^n$ total codes (for instance, `I16` uses 16 bits, or $65{,}536$ levels; `I14` uses 14 bits, or $16{,}384$ levels). Combined with the full-scale range, encoding depth sets the physical size of one step—the **LSB**, roughly $\text{range} / 2^{n-1}$ for symmetric signed values.
- **On-chip filters (anti-aliasing / low-pass):** Analog or digital low-pass filters built into the sensor attenuate high-frequency mechanical vibration and electronic noise before sampling. Checking the cutoff frequency and group delay matters because overly aggressive filtering smears fast transients, while insufficient filtering lets high-frequency noise fold back (alias) into the recording band.

### 2.3 Importance of header metadata

Including a **structured metadata header** inside each data file makes analyses reproducible and prevents silent unit mistakes across recording sessions, animals, or hardware revisions. When acquisition settings—such as full-scale measurement ranges, ADC bit encodings, and sampling rate—are stored alongside the data, processing scripts can configure scaling automatically instead of relying on brittle hardcoded values.

## 3. Coordinate frame transformations

## 3.1 Coordinate and rotation conventions

<figure align="center">
  <img src="../pictures/right_handed_reference_frame.png" alt="Right-handed reference frame" width="600" />
  <figcaption><em><b>Figure 1: Right-handed reference frame.</b></em></figcaption>
</figure>
<br>
<br>

- **Right-handed RF:** A three-dimensional Cartesian coordinate system whose orthogonal axes $(\hat{X}, \hat{Y}, \hat{Z})$ satisfy the cyclic cross-product relations $\hat{X} \times \hat{Y} = \hat{Z}$, $\hat{Y} \times \hat{Z} = \hat{X}$, and $\hat{Z} \times \hat{X} = \hat{Y}$. Point the fingers of your right hand from $+\hat{X}$ toward $+\hat{Y}$ (or index finger along $+\hat{X}$, middle finger along $+\hat{Y}$); your thumb points along $+\hat{Z}$. No rigid rotation alone can turn a right-handed frame into a left-handed one—doing so requires an improper transformation (reflection/mirroring, i.e., determinant $-1$).
- **Sign of rotations (right-hand rule):** Point the thumb of your right hand along the **positive** axis of rotation ($+\hat{X}$, $+\hat{Y}$, or $+\hat{Z}$); the direction your fingers curl defines a **positive** rotation angle ($+\theta$). Equivalently, when looking from the tip of the positive axis back toward the origin, positive rotations are **counter-clockwise (CCW)** and negative rotations are **clockwise (CW)**.
- **Active (vector) vs. passive (frame) rotations:** Always state which convention a matrix or angle represents:
  - *Active rotation* $R(\theta)$ moves a vector $\mathbf{v}$ inside a fixed frame to $\mathbf{v}' = R(\theta)\mathbf{v}$ (for a CCW rotation about $+\hat{Z}$ by $+\theta$, $\hat{X}$ rotates toward $+\hat{Y}$).
  - *Passive rotation* (change of basis) expresses the same physical vector in a rotated frame, using $R(-\theta) = R(\theta)^{\mathsf{T}}$.

### 3.2 Native sensor axes orientation

Each sub-sensor inside the MPU-9250 follows its own native axis convention in the chip datasheet, which must be checked before combining or interpreting channels anatomically.

<figure align="center">
  <img src="../pictures/MPU9250_axes_orientation.jpg" alt="MPU-9250 axes orientation" width="600" />
  <figcaption><em><b>Figure 2: MPU-9250 axes orientation.</b> Remapping the 3D magnetic flux vector in the accelerometer/gyroscope RF is achieved by applying the inversion matrix shown here.</em></figcaption>
</figure>
<br>
<br>

> [!NOTE]  
> Magnetometer axis alignment is not applied when magnetometer channels are excluded or discarded from the analysis pipeline.

### 3.3 Sensor placement in wireless IMU

In MPTek's wireless IMU, the MPU-9250 is mounted on the underside (bottom face) of the lower PCB. Because the chip sits on the bottom face and at an angle relative to the enclosure/head mount, raw sensor axes do not immediately match anatomical head coordinates.

<figure align="center">
  <img src="../pictures/MPTek_IMU_orientation.jpg" alt="MPU-9250 orientation in MPTek's wireless IMU." height="300" />
  <figcaption><em><b>Figure 3: MPU-9250 orientation in MPTek's wireless IMU.</b> In this IMU, the MPU-9250 is soldered on the bottom face of the lower PCB (a). On this bottom face, the sensor is soldered 45 deg CCW relative to the PCB (b). An <b>intermediate RF</b> is defined as the sensor RF rotated 45 deg CW. Expressing measured 3D acceleration and angular velocity vectors in this intermediate RF is equivalent to rotating them 45 deg CCW in the sensor RF. The <b>head RF</b> (c) is obtained by rotating the intermediate RF 180 deg about its X-axis. In c, the head RF is seen while still looking at the bottom face of the lower PCB with the sensor's Z-axis pointing toward the observer. Remapping 3D acceleration and angular velocity vectors from the intermediate RF to the head RF is equivalent to applying the inversion matrix shown in c.</em></figcaption>
</figure>

### 3.4 IMU placement on the head

<figure align="center">
  <img src="../pictures/IMU_with_casing_on_Ymetry_implant.jpg" alt="MPU-9250 orientation in MPTek's wireless IMU." height="300" />
  <figcaption><em><b>Figure 4: Placement of MPTek's wireless IMU on the head.</b> The wireless IMU (wearing a protective casing) is fitted to a custom 3D-printed titanium implant (Ymetry) fixed on the head. The head RF is a right-handed RF, with the X-axis pointing toward the nose, the Y-axis toward the left ear, and the Z-axis pointing above the head.</em></figcaption>
</figure>

### 3.5 Rotation and axis remapping to the head reference frame

Given how accelerometer, gyroscope, and magnetometer axes are oriented in the MPU-9250 (Fig. 2), how this sensor is placed in MPTek's wireless IMU (Fig. 3), and how the IMU is mounted on the head of animals (Fig. 4), the following transformations are necessary to express all signals in a common right-handed head RF ($+X$ toward the nose, $+Y$ toward the left ear, and $+Z$ along the head-vertical axis, pointing above the head):

1. **Magnetometer alignment (when used):** Align magnetometer axes to the accelerometer/gyroscope RF first (skipped when magnetometer data are not used).
2. **In-plane rotation about the Z-axis:** Express all signals in an **intermediate RF** (Fig. 3b), corresponding to the original accelerometer/gyroscope RF rotated $-45^\circ$ about its Z-axis (CW rotation with the Z-axis pointing toward the observer).
3. **Axis permutation and sign inversion:** Apply the axis-remapping / sign-inversion matrix (Fig. 3c) required by the PCB mount and head-implant geometry (Fig. 4) so that all channels share the target right-handed head RF.

> [!IMPORTANT]  
> Exact axis permutations, signs, and rotation angles depend on both the hardware assembly (PCB placement and implant orientation) and your experimental convention. Always verify them with known physical orientations (such as static gravity along $\pm X, \pm Y, \pm Z$ and known rotations) before trusting downstream spatial or kinematic analyses.

## 4. Loading IMU data

### 4.1 Essential steps

#### 4.1.1 Scaling raw integer counts to physical units

Before further processing, raw integer counts must be converted into physical units ($g$ for acceleration and $\text{deg/s}$ for angular velocity) using the configured full-scale gain/range and the ADC bit encoding resolution.

Working in physical units makes every downstream step physically meaningful and independent of raw integer bit depth:
- **Comparable thresholds and metrics:** Acceleration magnitudes, noise floors, and movement/immobility thresholds stay consistent across recordings with different range configurations.
- **Clean downstream math:** Subsequent coordinate rotations, filtering, and offset estimation operate on actual physical quantities rather than unscaled counts.

#### 4.1.2 Frame continuity and gap interpolation

Checking sample continuity and interpolating missing frames matters most for **wireless** or packetized acquisition systems where radio dropouts or buffer delays can drop samples. Even then, gap interpolation is **not critical when computing offsets**, where long-duration or stationary/baseline summaries are less sensitive to isolated missing samples than continuous time-domain filtering or strict sample-by-sample alignment.

#### 4.1.3 Reference frame remapping

All 3D vectors need to be brought into a **common right-handed RF aligned with the head** so that axes have consistent anatomical meaning across channels and analyses.

Because physical sensor mounting and axis conventions vary with the experimental setup and hardware assembly, it is essential to explicitly verify:
1. **Sensor axis orientation:** Which way the physical sensor package sits relative to the subject's head and how its native axes are labeled.
2. **System- and experiment-specific transformations:** The exact sequence of rotations and axis-remapping / sign-inversion steps required for that specific rig and mount—so all channels share a single, unambiguous right-handed head coordinate system.

### 4.2 Data file structure

In this repository, we are using an example data file generated using hardware from [MPTek](https://mptek.fr/).

IMU recordings are plain-text (`.txt`) files starting with a metadata header block:

```console
HEADER START
date: 20210114 @ 17h28min
Sensor type: MPU9250
Sensor interface: USB
Sensor version: 01
Acc range: +- 2g
Gyr range: +- 1000°/s
Mag range: +- 4800µT
Sampling frequency: 300Hz
Acc encoding: I16
Gyr encoding: I16
Mag encoding: I14
Acc filter: Acc @ 218.1Hz 1.88ms
Gyr filter: Gyro @ 250Hz 0.97ms
HEADER END
```

Below the header, the file contains a whitespace-delimited data table. Using 1-based column indexing:

  - column 1: IMU frame number.
  - columns 2–4: Raw accelerometer channels $(x, y, z)$.
  - columns 5–7: Raw gyroscope channels $(x, y, z)$.
  - columns 8–10: Raw magnetometer channels $(x, y, z)$.
  - column 11: Internal sensor temperature (raw ADC counts).
  - columns 12–19: Digital channels (e.g., for synchronization).