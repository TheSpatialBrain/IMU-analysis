# Reading IMU data

## Contents
- [IMU data structure](#1-IMU-data-structure)
- [Coordinate frame transformations](#2-Coordinate-frame-transformations)
- [Loading IMU data](#3-Loading-IMU-data)

## 1. IMU data structure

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

## 1. Abbreviations

IMU, RF, LSB

## 2. Coordinate frame transformations

### 2.1 Conventions

Right handed RF and sign of rotations

### 2.1 Native sensor axes orientation

Each sub-sensor inside the MPU-9250 follows its own native axis convention in the chip datasheet, which must be checked before combining or interpreting channels anatomically.

<figure align="center">
  <img src="../pictures/MPU9250_axes_orientation.jpg" alt="MPU-9250 axes orientation" width="600" />
  <figcaption><em><b>Figure 1: MPU-9250 axes orientation.</b> Remapping the 3D magnetic flux vector in the accelerometer/gyroscope reference frame is achieved by applying the inversion matrix shown here.</em></figcaption>
</figure>
<br>
<br>

> [!NOTE]  
> Magnetometer axis alignment is not applied when magnetometer channels are excluded or discarded from the analysis pipeline.

### 2.2 Sensor placement in wireless IMU

In MPTek's wireless IMU mini, the MPU-9250 is mounted on the underside (bottom face) of the lower printed circuit board (PCB). Because the chip sits on the bottom face and at an angle relative to the enclosure/head mount, raw sensor axes do not immediately match anatomical head coordinates.

<figure align="center">
  <img src="../pictures/MPTek_IMU_orientation.jpg" alt="MPU-9250 orientation in MPTek's wireless IMU." height="300" />
  <figcaption><em><b>Figure 2: MPU-9250 orientation in MPTek's wireless IMU.</b> In this IMU, the MPU-9250 is soldered on the bottom face of the lower PCB (a). On this bottom face, the sensor is soldered 45 deg counter-clockwise relative to the PCB (b). An <b>intermediate reference frame</b> (RF) is defined as the sensor RF rotated 45 deg clockwise. Expressing measured 3D acceleration and angular velocity vectors in this intermediate RF is equivalent to rotating them 
  45 counter-clockwise in the sensor RF. The <b>head reference frame</b> (c) is obtained by rotating the intermediate RF 180 deg about its x axis. In c, the head RF is seen while still looking at the bottom face of the lower PCB with the sensor's z axis pointing toward the observer. Remapping 3D acceleration and angular velocity vectors from the intermediate RF to the head RF is equivalent to applying the inversion matrix shown in c.</em></figcaption>
</figure>

### 2.3 IMU placement on the head

<figure align="center">
  <img src="../pictures/IMU_with_casing_on_Ymetry_implant.jpg" alt="MPU-9250 orientation in MPTek's wireless IMU." height="300" />
  <figcaption><em><b>Figure 3: Placement of MPTek's wireless IMU on the head.</b> The wireless IMU (wearing a protective casing) is fitted to a custom 3D-printed titanium implant (Ymetry) fixed on the head. The head reference frame is a right-handed RF, with the x-axis pointing toward the nose, the y-axis toward the left ear, and the z-axis pointing above the head.</em></figcaption>
</figure>

### 2.4 Rotation and axis remapping to the head reference frame

Given how accelerometer/gyroscope/magnetometer axes are oriented in the MPU-9250 (Fig. 1), how this sensor is placed in MPTek's wireless IMU (Fig. 2), and how the IMU is mounted on the head of animals (Fig. 3) the following transformations are necessary to express all signals in a common right-handed head reference frame ($`+x`$ toward the nose, $`+y`$ toward the left ear, and $`+z`$ along the head-vertical axis, pointing above the head):

  1. **Magnetometer alignment (when used)**: Align magnetometer axes to the accelerometer/gyroscope reference frame first (skipped when magnetometer data are not used).
  2. **In-plane rotation about the $z$-axis**: Express all signals in an **intermediate RF** (Fig. 2b), corresponding to the original acc/gyr RF rotated -45 deg about its $`z`$-axis (clockwise rotation with $`z`$ axis pointing toward observer).
  3. **Axis permutation and sign inversion**: Apply the axis-remapping / sign-inversion matrix (Fig. 2c) required by the PCB mount and head-implant geometry (Fig. 3) so that all channels share the target right-handed head RF.

> [!IMPORTANT]  
> Important: Exact axis permutations, signs, and rotation angles depend on both the hardware assembly (PCB placement and implant orientation) and your experimental convention. Always verify them with known physical orientations (such as static gravity along $\pm X, \pm Y, \pm Z$ and known rotations) before trusting downstream spatial or kinematic analyses.

## 3. IMU parameters

defining full-scale range vs. bit resolution/encoding for non specialists

Good practice : metadata

## 4. Loading IMU data

### 3.1 Importance of metadata

Including a **structured metadata header** directly inside each recording file is practical for reproducibility and prevents silent unit errors across sessions or hardware revisions. When acquisition settings—such as full-scale measurement ranges (`gain` / range settings for accelerometer, gyroscope, and magnetometer), ADC bit encodings, and sampling frequency—travel with the file, downstream processing can adapt automatically rather than relying on fragile hardcoded assumptions.

In sensor pipelines, **gain** (or full-scale range setting, such as $\pm g$ for acceleration or $\pm \text{deg/s}$ for angular velocity) defines the **physical span** mapped across the available digital output codes:
* **Dynamic range vs. resolution trade-off:** A wider gain/range accommodates fast movements or high-impact transients without clipping the ADC, whereas a narrower gain increases the physical resolution per digital count (LSB) for subtle movements or low-rate drift.
* **Cross-session consistency:** Tracking gain per channel ensures measurements remain comparable even if recording configurations change between experiments or sensor boards.

### 3.2 Scaling raw integer counts to physical units

Before further processing, raw integer counts must be converted into physical units ($g$ for acceleration and $\text{deg/s}$ for angular velocity) using the configured full-scale gain/range and the ADC bit encoding resolution.

Working in physical units makes every downstream step physically meaningful and independent of raw integer bit depth:
* **Comparable thresholds and metrics:** Acceleration magnitudes, noise floors, and movement/immobility thresholds stay consistent across recordings with different range configurations.
* **Clean downstream math:** Subsequent coordinate rotations, filtering, and offset estimation operate on actual physical quantities rather than unscaled counts.

### 3.3 Frame continuity and gap interpolation

Checking sample continuity and interpolating missing frames matters most for **wireless** or packetized acquisition systems where radio dropouts or buffer delays can drop samples. Even then, gap interpolation is **not critical when computing offsets**, where long-duration or stationary/baseline summaries are less sensitive to isolated missing samples than continuous time-domain filtering or strict sample-by-sample alignment.

### 3.4 Reference frame remapping

All 3D vectors need to be brought into a **common right-handed reference frame aligned with the head** so that axes have consistent anatomical meaning across channels and analyses.

Because physical sensor mounting and axis conventions vary with the experimental setup and hardware assembly, it is essential to explicitly verify:
1. **Sensor axis orientation:** Which way the physical sensor package sits relative to the subject's head and how its native axes are labeled.
2. **System- and experiment-specific transformations:** The exact sequence of rotations and axis-remapping / sign-inversion steps required for that specific rig and mount—so all channels share a single, unambiguous right-handed head coordinate system.