# This file is part of the standard testthat setup: it runs the tests in
# tests/testthat/ during R CMD check. Run them interactively with
# devtools::test() or testthat::test_local() from analysis/R.

library(testthat)
library(imuAnalysis)

test_check("imuAnalysis")
