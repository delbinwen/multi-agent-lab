import pytest

from src.wilson import wilson_ci

TOL = 0.001


def _close(actual, expected):
    return all(abs(a - e) <= TOL for a, e in zip(actual, expected)) and len(actual) == 2


def test_example_9_10():
    assert _close(wilson_ci(9, 10), (0.596, 0.982))


def test_example_4_5():
    assert _close(wilson_ci(4, 5), (0.376, 0.964))


def test_example_0_300():
    assert _close(wilson_ci(0, 300), (0.0, 0.0126))


def test_example_10_10():
    assert _close(wilson_ci(10, 10), (0.722, 1.0))


def test_example_5_0():
    with pytest.raises(ValueError):
        wilson_ci(5, 0)


def test_example_6_5():
    with pytest.raises(ValueError):
        wilson_ci(6, 5)


def _all_cases():
    for n in range(1, 51):
        for k in range(0, n + 1):
            yield k, n


def test_invariant_bounds_ordered_in_unit_interval():
    for k, n in _all_cases():
        low, high = wilson_ci(k, n)
        assert 0 <= low <= high <= 1, (k, n, low, high)


def test_invariant_contains_point_estimate():
    for k, n in _all_cases():
        low, high = wilson_ci(k, n)
        assert low <= k / n <= high, (k, n, low, high)


def test_invariant_symmetry():
    for k, n in _all_cases():
        low = wilson_ci(k, n)[0]
        mirrored_high = wilson_ci(n - k, n)[1]
        assert abs(low - (1 - mirrored_high)) <= 1e-12, (k, n)
