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

---

## 2. Loading IMU data

Use `load_imu()` to import IMU data from MPTek text files. The function:

1. Reads the header metadata.
2. Interpolates missing samples (gaps).
3. Selects the relevant columns.
4. Applies physical-unit scaling.
5. Optionally performs RF alignment.
6. Returns the data as a multivariate time series, with acceleration (`ax`, `ay`, `az`) in $g$, angular velocity (`gx`, `gy`, `gz`) in $\text{deg/s}$, and temperature (`temp`) in $^\circ\text{C}$.
  
``` R
fname <- "~/Git/IMU-analysis/data/calibration_data.txt"
imu <- load_imu(fname)
head(imu)
```
``` console
Time Series:
Start = c(0, 1) 
End = c(0, 6) 
Frequency = 300 
                     ax          ay       az       gx        gy        gz     temp
0.000000000 -0.01622755 -0.04384891 1.033203 1.898968 -1.078959 -6.134033 27.18205
0.003333333 -0.01536438 -0.04194994 1.026611 1.985285 -1.640018 -5.981445 26.99036
0.006666667 -0.01588228 -0.04626578 1.028564 1.963706 -1.661597 -6.225586 26.84659
0.010000000 -0.01657282 -0.04074150 1.031982 1.963706 -1.316330 -6.347656 26.84659
0.013333333 -0.02088865 -0.04091414 1.029785 2.006864 -1.402647 -6.103516 26.99036
0.016666667 -0.01622755 -0.04281311 1.025391 1.985285 -1.381068 -5.920410 26.84659
```

## 3. Plotting IMU data

`plot_imu_dg()` renders a synchronized, interactive HTML/JavaScript visualization of the output of `load_imu()`. It is designed for exploratory quality control and event inspection rather than static publication figures.

```R
plot_imu_dg(imu, tlim = c(0, 60))  # first minute; zoom with the mouse or the range selector
```

The panels share their time axis: zooming in one zooms all of them. Long recordings are slow to display, so `tlim` (in s) limits the plot to a time window.

`plot_imu_dg()` finds the columns from their names (`ax`, `acc_x`, `gyro_x`, ...). When the data also holds the output of an attitude filter (quaternions, or gravitational acceleration columns such as `AGx` or `ax_G`), it shows the gravitational acceleration over the raw acceleration, the non-gravitational acceleration and the angular velocity in three panels: see walkthrough 4, [section 5](4_running_ahrs_filters.md#5-gravitational-and-non-gravitational-acceleration).