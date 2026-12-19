import numpy as np
import pytest

from imu_utilities.utilities import find_blocks
from imu_utilities.utilities import find_block_bounds




def test_multiple_contiguous_blocks():
    res = find_blocks([1, 2, 3, 6, 7])
    assert res["nblocks"] == 2
    assert [b.tolist() for b in res["blocks"]] == [[1, 2, 3], [6, 7]]


def test_as_lists_option():
    res = find_blocks([10, 11, 20], as_lists=True)
    assert res == {"nblocks": 2, "blocks": [[10, 11], [20]]}


def test_single_element():
    res = find_blocks([42])
    assert res["nblocks"] == 1
    assert res["blocks"][0].tolist() == [42]


def test_empty_input_raises():
    with pytest.raises(ValueError, match="non-empty"):
        find_blocks([])


@pytest.mark.parametrize("bad", [[1, 1, 2], [3, 2, 1], [1, 5, 4]])
def test_non_strictly_ascending_raises(bad):
    with pytest.raises(ValueError, match="strictly ascending"):
        find_blocks(bad)


def test_non_1d_raises():
    with pytest.raises(ValueError, match="1D"):
        find_blocks(np.ones((2, 2), dtype=np.int64))


def test_bounds_kernel_parity():
    x = np.array([0, 1, 2, 5, 6, 9], dtype=np.int64)
    starts, ends = find_block_bounds(x)
    assert starts.tolist() == [0, 3, 5]
    assert ends.tolist() == [2, 4, 5]