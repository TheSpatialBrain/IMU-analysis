# Contiguous-block detection ----

#' Find Contiguous Blocks in an Ascending Integer Vector
#'
#' Splits a strictly ascending integer vector into contiguous runs (blocks) of
#' consecutive integers differing by 1. Used by \code{compute_offsets()} to
#' group the sample indices that fall below the immobility threshold into
#' immobility periods. Base-R equivalent of \code{find_blocks()} in the Python
#' package \code{imu_analysis}.
#'
#' @param x An integer (or whole-number numeric) vector sorted in strictly
#'   ascending order, such as the output of \code{which()}.
#'
#' @return A named list with two elements:
#'   \describe{
#'     \item{nblocks}{Integer scalar giving the number of contiguous blocks
#'       (0 for an empty input).}
#'     \item{blocks}{Unnamed list of integer vectors, each containing one
#'       contiguous block.}
#'   }
#'
#' @examples
#' find_blocks(c(1L, 2L, 3L, 6L, 7L, 10L))
#' # $nblocks: 3; $blocks: 1:3, 6:7, 10
#'
#' @export
find_blocks <- function(x) {
  if (!is.numeric(x) || any(is.na(x)) || any(x != round(x))) {
    stop("`x` must be a vector of whole numbers without NA.", call. = FALSE)
  }
  x <- as.integer(x)
  if (length(x) == 0) return(list(nblocks = 0L, blocks = list()))
  if (any(diff(x) < 1L)) stop("`x` must be strictly ascending.", call. = FALSE)
  blocks <- unname(split(x, cumsum(c(1L, diff(x) != 1L))))
  list(nblocks = length(blocks), blocks = blocks)
}
