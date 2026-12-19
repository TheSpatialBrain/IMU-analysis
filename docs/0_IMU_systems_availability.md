# IMU Acquisition Systems and Suppliers for Rodents

## Contents
- [1. Overview](#1-overview)
- [2. Champalimaud Hardware Platform (HARP / WEAR)](#2-champalimaud-hardware-platform-harp--wear)
- [3. MPTek (Custom Embedded IMU Hardware)](#3-mptek-custom-embedded-imu-hardware)
- [4. Other Rodent IMU & Multimodal Suppliers](#4-other-rodent-imu--multimodal-suppliers)
- [5. Comparative Summary](#5-comparative-summary)
- [6. Selection Criteria](#6-selection-criteria)

## 1. Overview

Inertial measurement units (IMUs) are increasingly used in rodent neurophysiology and behavioral tracking to capture high-rate head kinematics without relying solely on multi-camera optical reconstruction. In practice, available acquisition ecosystems fall into three categories:

1. **Turnkey/ecosystem-coupled platforms** (e.g., Champalimaud's HARP/WEAR), which prioritize tight hardware synchronization and standardized workflows at the cost of software/hardware lock-in.
2. **Bespoke embedded engineering** (e.g., MPTek), which delivers custom form factors, connectors, and direct acquisition formats tailored to specific rigs and analysis stacks.
3. **Multimodal electrophysiology/imaging headstages & industrial/research IMUs** (e.g., Open Ephys ONIX, SpikeGadgets, Inertia Technology), where IMU streams are bundled with neural recording, commutator control, or multi-node wireless telemetry.

## 2. Champalimaud Hardware Platform (HARP / WEAR)

The Champalimaud Foundation hardware ecosystem ([cf-hw.org](https://www.cf-hw.org/harp/wear)) centers on **HARP** (event-based, hardware-synchronized acquisition) and the **WEAR** motion/stimulation family.

- **Architecture & lock-in:** Imposes dedicated **WEAR** hardware (wired/wireless sensor nodes and the WEAR Basestation) and tightly integrates with **Bonsai** visual reactive programming for experiment control and native device support.
- **Reported capabilities:** 9-axis inertial sensing (accelerometer, gyroscope, magnetometer), wired/wireless modes, sub-gram to ~2 g wireless nodes (e.g., v2.1 ~2 g, v3.1 ~0.8 g, up to 200 Hz wireless via basestation) and ultra-light wired/stimulation variants (<200 mg, up to 500 Hz via basestation), plus hardware I/O and trigger/camera synchronization.
- **Strengths:** Mature synchronization across HARP peripherals, established adoption in behavioral neuroscience, and turnkey I/O integration.
- **Limitations:** Less attractive if a lab wants to avoid Bonsai, maintain language-agnostic acquisition pipelines (e.g., R/Python/C++ direct-to-disk), or modify low-level sensor/firmware behavior independently.

## 3. MPTek (Custom Embedded IMU Hardware)

[MPTek](https://mptek.fr/) operates as a freelance embedded software/hardware engineering option building custom IMU hardware and acquisition software around customer specifications rather than forcing a rigid proprietary suite.

- **Architecture & flexibility:** Custom PCB/sensor assemblies (such as compact MPU-9250-based wired/wireless modules and Samtec-style board-to-board headers) and plain-text/headered logging workflows that fit existing lab analysis pipelines (such as R/Python/MATLAB).
- **Strengths:** Tailored mechanical footprints, implant/connector compatibility, custom header metadata, and freedom from ecosystem-mandated GUIs or runtime lock-in.
- **Limitations:** Higher engineering coordination overhead (revision control, spares, documentation, calibration ownership) and smaller-vendor lead-time sensitivity compared to catalogued platforms.

## 4. Other Rodent IMU & Multimodal Suppliers

Standalone rodent-specific 3rd-party IMU vendors are comparatively sparse; most alternatives sit inside broader electrophysiology, imaging, or inertial-telemetry ecosystems:

- **Open Ephys (ONIX & Miniscope ecosystems):** Multimodal headstages (e.g., ONIX 64-ch and Neuropixels headstages with integrated BNO055 9-axis IMUs; Miniscope V4/V4.5 orientation sensing) supporting 3D orientation tracking, Bonsai workflows, and active torque-free commutation. Best when IMU data must be co-registered with spikes or calcium imaging.
- **SpikeGadgets:** Wireless/datalogging headstages for freely moving rodents (and larger models), primarily oriented toward high-channel electrophysiology where auxiliary motion channels support behavior rather than serving as a minimal standalone IMU.
- **Inertia Technology (ProMove-V):** Industrial/biomechanics wireless inertial nodes with synchronized gateways and SDKs; generally better suited to larger animals, rigs, or benchmark instrumentation than chronic mouse head implants.
- **Academic / open-source wireless telemetry (e.g., WILD-style modular platforms):** Emerging low-power/Bluetooth neuro-behavioral boards useful for custom closed-loop prototypes, though typically requiring internal validation and maintenance.

## 5. Comparative Summary

| System / Supplier | Primary Model | Software / Ecosystem Coupling | Typical Rodent Fit | Key Trade-off |
| :--- | :--- | :--- | :--- | :--- |
| **Champalimaud (HARP / WEAR)** | Dedicated WEAR + Basestation | High (WEAR HW + Bonsai) | Mice & rats (wired/wireless) | Great sync; ecosystem lock-in |
| **MPTek** | Custom embedded IMU & SW | Low (customer-defined) | Rats & custom rigs | Tailored fit; bespoke maintenance |
| **Open Ephys (ONIX)** | Multimodal ephys/optical + IMU | Medium–High (ONIX / Bonsai) | Mice & rats (ephys/imaging) | Co-registered neural+IMU; higher cost |
| **SpikeGadgets** | Wireless/datalogging headstages | Vendor-aligned ephys stack | Rats & larger rodents | Heavy for IMU-only use cases |
| **Inertia Technology** | ProMove-V wireless nodes | Gateway + SDK | Rigs / larger subjects | Over-massed for chronic mice |

## 6. Selection Criteria

- **Choose HARP / WEAR** when multi-device hardware timing, camera/valve triggers, and Bonsai pipelines are already standard in the lab.
- **Choose MPTek (or custom embedded)** when implant geometry, connector pinouts, raw file formats, or non-Bonsai acquisition/calibration code take priority.
- **Choose Open Ephys ONIX / SpikeGadgets** when inertial sensing is secondary to chronic electrophysiology or miniscope imaging and commutator control.
