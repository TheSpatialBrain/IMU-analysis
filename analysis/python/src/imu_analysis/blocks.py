"""Contiguous-block detection in sorted index arrays (Numba-accelerated)."""

import numpy as np
from numba import njit


@njit(cache=True)
def find_block_bounds(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return inclusive (starts, ends) index arrays for contiguous integer runs."""
    n = x.shape[0]
    if n == 0:
        raise ValueError("Input array must be non-empty.")

    for i in range(n - 1):
        if x[i + 1] - x[i] < 1:
            raise ValueError("Values must be strictly ascending.")

    # Worst case: every element starts its own block
    starts = np.empty(n, dtype=np.int64)
    ends = np.empty(n, dtype=np.int64)

    block_idx = 0
    start = 0
    for i in range(n - 1):
        if x[i + 1] > x[i] + 1:
            starts[block_idx] = start
            ends[block_idx] = i
            block_idx += 1
            start = i + 1

    starts[block_idx] = start
    ends[block_idx] = n - 1
    block_idx += 1

    return starts[:block_idx], ends[:block_idx]


def find_blocks(x, *, as_lists: bool = False) -> dict[str, object]:
    """Python parity wrapper for Rcpp `findblocksCpp()`."""
    arr = np.asarray(x, dtype=np.int64)
    if arr.ndim != 1:
        raise ValueError("`x` must be a 1D integer array.")

    starts, ends = find_block_bounds(arr)
    if as_lists:
        blocks = [arr[s : e + 1].tolist() for s, e in zip(starts, ends)]
    else:
        blocks = [arr[s : e + 1].copy() for s, e in zip(starts, ends)]

    return {
        "nblocks": len(blocks),
        "blocks": blocks,
    }