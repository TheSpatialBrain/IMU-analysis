# Reading IMU data

## IMU data structure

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

## Determining transformations to express inertial data in a right-hand reference frame

## Sensor axes orientation

<figure align="center">
  <img src="../pictures/MPU9250_axes_orientation.jpg" alt="MPU-9250 axes orientation" width="600" />
  <figcaption><em>MPU-9250 axes orientation, as per its documentation.</em></figcaption>
</figure>

> [!NOTE]  
> Note that the mag inversion matrix is not currently used, as magnetometer data are discarded.

## Sensor placement in wireless IMU

In MPTek's wireless IMU mini, the MPU-9250 is soldered on the bottom face of the lower PCB.

<figure align="center">
  <img src="../pictures/MPTek_IMU_orientation.jpg" alt="MPU-9250 orientation in MPTek's wireless IMU." height="300" />
  <figcaption><em>MPU-9250 orientation in MPTek's wireless IMU.</em></figcaption>
</figure>

# Rotation and axes inversion

Given the orientation of the MPU-9250 in the wireless IMU (Fig. 3) and the placement of the IMU on the head implant (Fig. 4), the following transformations are necessary to obtain inertial signals in the head reference frame (RF):

  1. ~~Apply **mag inversion matrix** to obtain all signals (acc/gyr/mag) in the same (original acc/gyr) RF.~~ (step bypassed because magnetometer data are discarded)
  2. Express all signals (acc/gyr~~/mag~~) in an **intermediate RF** (Fig. 3), corresponding to the original acc/gyr RF rotated -45° about its z axis (clockwise rotation with z axis pointing toward observer).
  3. Apply second inversion matrix (Fig. 3) to bring signals from the **intermediate RF** into the **head RF**.

> [!NOTE]  
> In case sensor saturation occurs, meaning that the chosen range is too small (e.g. +/- 250 deg/s for gyroscopes), the rotation step might produce values exceeding the chosen range.


## Loading IMU data

