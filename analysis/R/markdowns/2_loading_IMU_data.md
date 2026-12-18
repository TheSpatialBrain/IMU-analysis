# Loading IMU data

## 1. Data file structure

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