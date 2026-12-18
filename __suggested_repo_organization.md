```
IMU_calibration/
├── README.md                        # Overview, quickstart, rig summary, and links to docs
├── LICENSE                          # Chosen open-source / lab license (e.g., MIT + CERN-OHL for hardware)
├── .gitignore                       # Root ignore rules (OS, IDE, build artifacts, large data/renders)
│
├── docs/                            # Guides, calibration math, rig assembly notes, wiring & pinouts
│   ├── calibration-protocol.md      # Static holds, Fibonacci sphere targets, offset & scale fitting
│   ├── rig-assembly-and-wiring.md   # Mechanical build notes, stepper drivers, limit/home setup
│   └── tilt-and-orientation.md      # Gravity-norm, tilt estimation, and sensor-frame conventions
│
├── cad/                             # SolidWorks CAD files & manufacturing exports
│   ├── solidworks/                  # Native .SLDPRT, .SLDASM, .SLDDRW assemblies and parts
│   │   └── .gitignore               # Ignores SolidWorks temp/backup/lock files (~$*, *.bak, etc.)
│   ├── exports/                     # Neutral exchange & fabrication files (.STEP, .STL, drawings PDF)
│   └── bom/                         # Bill of materials (.csv / .xlsx) and fastener/motor specs
│
├── firmware/                        # Stepper motor rig control code (Arduino / C++ / Python serial)
│   ├── stepper-rig-controller/      # Main microcontroller firmware sketch/project
│   └── host-scripts/                # Optional scripts to stream calibration pose schedules to rig
│
├── analysis/                        # R Markdown & Jupyter notebooks + reusable R/Python scripts
│   ├── r/                           # R scripts and R Markdown (.Rmd) workflows
│   │   ├── R/                       # Reusable functions (kinematics, Fibonacci sphere, offset optim)
│   │   ├── 01_imu_calibration.Rmd
│   │   ├── 02_tilt_orientation.Rmd
│   │   └── 03_imu_processing_extras.Rmd
│   └── python/                      # Python modules and Jupyter notebooks (.ipynb)
│       ├── src/                     # Reusable Python modules (.py)
│       ├── 01_imu_calibration.ipynb
│       ├── 02_tilt_orientation.ipynb
│       └── 03_imu_processing_extras.ipynb
│
├── data/                            # Example datasets and sample calibration runs
│   ├── .gitignore                   # Keeps small example files tracked, ignores bulky raw logs
│   └── example-runs/                # Curated, small sample CSV/HDF5/JSON datasets for notebooks
│
└── figures/                         # Static images, rig photos, diagrams, and rendered notebook plots
    ├── rig-photos/                  # Photographs of the assembled two-motor rig and wiring
    ├── diagrams/                    # Block diagrams, coordinate frame schematics, flowcharts
    └── generated/                   # Exported plots used in README / docs (or ignored if regenerated)
```