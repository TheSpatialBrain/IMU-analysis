# Third-party code

Parts of the R package `imuAnalysis` are adapted from other projects, under the licenses below (the Python package `imu_analysis` has the same functions, see `analysis/python/THIRD_PARTY_LICENSES.md`).

## angle_visualization

`R/sphere.R` and `R/sphere_plotting.R` adapt code from [angle_visualization](https://github.com/rfayat/angle_visualization) (commit `a4f48c9`): coordinate conversions, map plots of 3D directions, the Fibonacci-sphere triangulation and spherical histogram, and the 3D drawing helpers. The map projection (without cartopy), the triangulation and the histogram algorithm are re-implemented.

```
MIT License

Copyright (c) 2021 Romain Fayat

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## DISSeCT

`R/sphere.R` and `R/sphere_plotting.R` also adapt general helpers from [DISSeCT](https://github.com/rfayat/DISSeCT): `get_angle()` (`angle_between()`), `get_azimuth_estimate()` (`heading_vector()`), `plot_sphere()`, `plot_xyz()`, `plot_gradient()` and `plot_projected_euclidean_gradient()`.

```
MIT License

Copyright (c) 2023 Romain Fayat

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
