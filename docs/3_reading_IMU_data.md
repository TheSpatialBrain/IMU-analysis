# Reading IMU data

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

## 2. Transformations to express inertial data in a right-hand reference frame

### 2.1 Sensor axes orientation

<figure align="center">
  <img src="../pictures/MPU9250_axes_orientation.jpg" alt="MPU-9250 axes orientation" width="600" />
  <figcaption><em>Figure 1: MPU-9250 axes orientation, as per its documentation.</em></figcaption>
</figure>
<br>
<br>

> [!NOTE]  
> Note that the mag inversion matrix is not currently used, as magnetometer data are discarded.

### 2.2 Sensor placement in wireless IMU

<figure align="center">
  <img src="../pictures/MPTek_IMU_orientation.jpg" alt="MPU-9250 orientation in MPTek's wireless IMU." height="300" />
  <figcaption><em><b>Figure 2: MPU-9250 orientation in MPTek's wireless IMU.</b> In this IMU, the MPU-9250 is soldered on the bottom face of the lower PCB (a). On this bottom face, the sensor is soldered 45 deg counter-clockwise relative to the PCB (b). An intermediate reference frame (RF) is defined as the sensor RF rotated 45 deg clockwise. Expressing measured 3D acceleration and angular velocity vectors in this intermediate RF is equivalent to rotating them 45 counter-clockwise in the sensor RF. The head reference frame is obtained by rotating the intermediate RF 180 deg about its x axis.
  (</em></figcaption>
</figure>

## 2.3 Rotation and axes inversion

Given the orientation of the MPU-9250 in the wireless IMU (Fig. 3) and the placement of the IMU on the head implant (Fig. 4), the following transformations are necessary to obtain inertial signals in the head reference frame (RF):

  1. ~~Apply **mag inversion matrix** to obtain all signals (acc/gyr/mag) in the same (original acc/gyr) RF.~~ (step bypassed because magnetometer data are discarded)
  2. Express all signals (acc/gyr~~/mag~~) in an **intermediate RF** (Fig. 2), corresponding to the original acc/gyr RF rotated -45° about its z-axis (clockwise rotation with z axis pointing toward observer).
  3. Apply second inversion matrix (Fig. 2) to bring signals from the **intermediate RF** into the **head RF**.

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