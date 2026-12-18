# TODO

## R side
- Find out if Rcpp functions work out-of-the-box on another machine, or what is necessary to make them work.
- Complete analysis/R/markdown/3_computing_offsets.md
- Make rgl window larger in plot_pitch_roll_sequence() and plot_fibonacci_sphere() 

## Python side
- Notebooks 2_loading_IMU_data.ipynb and 3_computing_offsets.ipynb

## Repo level
- Test installation from scratch on naive machine
- Review repo with Claude
- Integrate tilt estimation (Magdwick on R side and ahrs on python side)
- On python side, see how to integrate Romain's functions (EKF written un numba)
- Change repo name and package name in R to IMU_analysis