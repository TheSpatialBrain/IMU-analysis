# Reading IMU data

## Contents
- [IMU data structure](#1-IMU-data-structure)
- [Coordinate frame transformations](#2-Coordinate-frame-transformations)
- [Loading IMU data](#3-Loading-IMU-data)

## 1. IMU data structure

In this repository, we are using an example data files generated using hardware from [MPTek](https://mptek.fr/).

IMU data files are simple `.txt` files with the following header structure:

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

They contain a table with the following columns (using 1-based indexing):
  - column 1: imu frame number
  - columns 2 to 4: raw acceleration values
  - columns 5 to 7: raw gyroscope values
  - columns 8 to 10: raw magnetometer values
  - column 11: sensor temperature
  - column 19: inbound sync
  - other columns are unused

## 2. Coordinate frame transformations

### 2.1 Sensor axes orientation

<figure align="center">
  <img src="../pictures/MPU9250_axes_orientation.jpg" alt="MPU-9250 axes orientation" width="600" />
  <figcaption><em><b>Figure 1: MPU-9250 axes orientation.</b> Remapping the 3D magnetic flux vector in the accelerometer/gyroscope reference frame is achieved by applying the inversion matrix shown here.</em></figcaption>
</figure>
<br>
<br>

> [!NOTE]  
> Note that the mag inversion matrix is not currently used, as magnetometer data are discarded.

> [!IMPORTANT]  
> Each sensor model comes with a detailed documentation, which includes a description of axes orientation. Carefully read this documentation, as axes orientation may vary across models.

### 2.2 Sensor placement in wireless IMU

<figure align="center">
  <img src="../pictures/MPTek_IMU_orientation.jpg" alt="MPU-9250 orientation in MPTek's wireless IMU." height="300" />
  <figcaption><em><b>Figure 2: MPU-9250 orientation in MPTek's wireless IMU.</b> In this IMU, the MPU-9250 is soldered on the bottom face of the lower PCB (a). On this bottom face, the sensor is soldered 45 deg counter-clockwise relative to the PCB (b). An <b>intermediate reference frame</b> (RF) is defined as the sensor RF rotated 45 deg clockwise. Expressing measured 3D acceleration and angular velocity vectors in this intermediate RF is equivalent to rotating them 45 counter-clockwise in the sensor RF. The <b>head reference frame</b> (c) is obtained by rotating the intermediate RF 180 deg about its x axis. In c, the head RF is seen while still looking at the bottom face of the lower PCB with the sensor's z axis pointing toward the observer. Remapping 3D acceleration and angular velocity vectors from the intermediate RF to the head RF is equivalent to applying the inversion matrix shown in c.</em></figcaption>
</figure>

### 2.3 IMU placement on the head

<figure align="center">
  <img src="../pictures/IMU_with_casing_on_Ymetry_implant.jpg" alt="MPU-9250 orientation in MPTek's wireless IMU." height="300" />
  <figcaption><em><b>Figure 3: Placement of MPTek's wireless IMU on the head.</b> The wireless IMU (wearing a protective casing) is fitted to a custom 3D-printed titanium implant (Ymetry) fixed on the head. The head reference frame is a right-handed RF, with the $`x`$-axis pointing toward the nose, the $`y`$-axis toward the left ear, and the $`z`$-axis pointing above the head.</em></figcaption>
</figure>

### 2.4 Rotation and axes inversion

Given how accelerometer/gyroscope/magnetometer axes are oriented in the MPU-9250 (Fig. 1), how this sensor is placed in MPTek's wireless IMU (Fig. 2), and how the IMU is mounted on the head of animals (Fig. 3) the following transformations are necessary to express all signals in a common right-handed head reference frame ($`+x`$ toward the nose, $`+y`$ toward the left ear, and $`+z`$ along the head-vertical axis, pointing above the head):

  1. Apply the **magnetometer inversion matrix** (Fig. 1) to obtain all signals (acc/gyr/mag) in the same (original acc/gyr) RF (step bypassed here because magnetometer data are discarded).
  2. Express all signals in an **intermediate RF** (Fig. 2b), corresponding to the original acc/gyr RF rotated -45 deg about its $`z`$-axis (clockwise rotation with $`z`$ axis pointing toward observer).
  3. Apply **final inversion matrix** (Fig. 2c) to bring signals from the **intermediate RF** into the **head RF**, consistently with how the IMU is mounted on the head (Fig. 3).

## 3. Loading IMU data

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