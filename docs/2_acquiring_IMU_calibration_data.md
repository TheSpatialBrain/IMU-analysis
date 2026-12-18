# Generating an IMU calibration recording for offset computation

## Contents
- [1. Overview](#1-overview)
- [2. Warm-up phase (thermal stabilization)](#2-warm-up-phase-thermal-stabilization)
- [3. Orientation sampling strategy](#3-orientation-sampling-strategy)
- [4. Acquisition procedures](#4-acquisition-procedures)
  - [4.1 Automated two-motor calibration rig](#41-automated-two-motor-calibration-rig)
  - [4.2 Manual placement / holding protocol](#42-manual-placement--holding-protocol)
- [5. Quality checklist before saving](#5-quality-checklist-before-saving)

## 1. Overview

This procedure describes how to record an IMU data file dedicated to **post-hoc offset (bias) calculation** in the native (unmapped) sensor reference frame (RF). The recording must contain a sequence of static poses separated by transitions so that:
- **Gyroscope offsets** can be estimated from the mean signal during immobile holds.
- **Accelerometer offsets** can be fitted by numerical optimization against the expected $1\,g$ gravity norm across diverse 3D orientations.

## 2. Warm-up phase (thermal stabilization)

Before acquiring the calibration file, power on the IMU (and wireless link/DAQ if used) and allow a **5-minute warm-up period** prior to starting data collection.

Sensor biases in digital MEMS inertial sensors drift with temperature as internal electronics and the package reach thermal equilibrium. Recording immediately from cold start mixes transient thermal drift into the estimated offsets, degrading both gyroscope zero-rate estimates and accelerometer norm minimization.

## 3. Orientation sampling strategy

To make the accelerometer optimization well-conditioned and avoid collinearity or blind spots:
- **Cover the sphere broadly:** Sample **at least 5–6 distinct orientations** distributed all around the 3D sphere (including positive and negative excursions across multiple axes, not just a single plane).
- **Hold each pose for several seconds:** Keep the IMU stationary for several seconds per orientation so averaging reduces random noise and leaves clean, unambiguous static segments for segmentation.
- **Include clear transitions:** Move between poses deliberately so transition frames are easy to exclude during immobility detection.

## 4. Acquisition procedures

### 4.1 Automated two-motor calibration rig

An automated **two-motor calibration rig** is the most convenient and repeatable option:
- Program a sequence of angle pairs covering the sphere (see the [rig description](../rig/README.md) and [`1_generating_angle_pairs.md`](../analysis/R/markdowns/1_generating_angle_pairs.md)).
- Automatically cycles through poses with fixed dwell times (several seconds per position), reducing operator fatigue, ensuring consistent spherical coverage, and making logs reproducible across sessions.
- Verify that motor cabling/tethers cannot snag or pull on the IMU during rotations.

### 4.2 Manual placement / holding protocol

If the two-motor rig is unavailable, you can still generate a valid calibration file manually by placing or holding the IMU in **at least 5–6 orientations** around the sphere:
- **Strict immobility is mandatory:** Each dwell window must be genuinely static—micro-tremors, finger adjustments, or desk vibrations bias gyroscope means and distort accelerometer norm residuals.
- **Prefer rigid supports over hand-holding:** Resting the IMU (or its mount) against stable, non-vibrating surfaces/jigs at different tilts is generally cleaner than holding it by hand.
- **Wait after settling:** Allow a brief settling moment after placing the sensor before counting the several-second static hold.

## 5. Quality checklist before saving

- [ ] **5-minute warm-up** completed before starting the recording.
- [ ] **Header metadata intact** (ranges/gains, encodings, sampling rate, filters).
- [ ] **At least 5–6 orientations** spanning all around the sphere.
- [ ] **Several seconds of true immobility** per pose, with clean transitions.
- [ ] **File saved in the native mount/RF** (before applying any downstream coordinate remapping).