# Tests for find_blocks() (contiguous runs in an ascending integer vector).

test_that("splits an ascending vector into contiguous blocks", {
  res <- find_blocks(c(1L, 2L, 3L, 6L, 7L, 10L))
  expect_identical(res$nblocks, 3L)
  expect_identical(res$blocks, list(1:3, 6:7, 10L))
})

test_that("handles a single block, a single value and an empty input", {
  expect_identical(find_blocks(5:9)$blocks, list(5:9))
  expect_identical(find_blocks(4L)$blocks, list(4L))
  expect_identical(find_blocks(integer(0)), list(nblocks = 0L, blocks = list()))
})

test_that("accepts the output of which() on a logical vector", {
  x <- c(0, 0, 1, 1, 1, 0, 1, 1, 0)
  res <- find_blocks(which(x == 1))
  expect_identical(res$blocks, list(3:5, 7:8))
})

test_that("rejects unsorted, duplicated or non-integer input", {
  expect_error(find_blocks(c(3L, 1L, 2L)), "strictly ascending")
  expect_error(find_blocks(c(1L, 2L, 2L)), "strictly ascending")
  expect_error(find_blocks(c(1, 2.5)), "whole numbers")
  expect_error(find_blocks(c(1L, NA)), "whole numbers")
})
