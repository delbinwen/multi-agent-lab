import ast
import inspect
import sys
from pathlib import Path

import pytest

from src.wilson import wilson_ci

TOL = 0.001


def _all_inputs():
    for n in range(1, 51):
        for k in range(0, n + 1):
            yield k, n


def _check_example(actual, expected):
    assert len(actual) == 2
    assert abs(actual[0] - expected[0]) <= TOL
    assert abs(actual[1] - expected[1]) <= TOL


# ---- REQ-001 ----
def test_req001_return_shape():
    result = wilson_ci(9, 10)
    assert isinstance(result, tuple)
    assert len(result) == 2
    assert all(isinstance(x, float) for x in result)


def test_req001_return_floats_at_edges():
    for k, n in [(0, 1), (1, 1), (0, 300), (10, 10)]:
        result = wilson_ci(k, n)
        assert isinstance(result, tuple)
        assert len(result) == 2
        assert all(isinstance(x, float) for x in result)


def test_req001_default_z():
    sig = inspect.signature(wilson_ci)
    assert sig.parameters["z"].default == 1.96
    assert wilson_ci(9, 10) == wilson_ci(9, 10, 1.96)
    assert wilson_ci(9, 10, z=1.96) == wilson_ci(9, 10)


# ---- REQ-002 ----
def test_req002_stdlib_only():
    path = Path(__file__).resolve().parent.parent / "src" / "wilson.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    stdlib = sys.stdlib_module_names
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in stdlib, alias.name
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative import not allowed"
            assert node.module.split(".")[0] in stdlib, node.module


# ---- REQ-003 ----
def test_req003_example_9_10():
    _check_example(wilson_ci(9, 10), (0.596, 0.982))


def test_req003_example_4_5():
    _check_example(wilson_ci(4, 5), (0.376, 0.964))


def test_req003_example_0_300():
    _check_example(wilson_ci(0, 300), (0.0, 0.0126))


def test_req003_example_10_10():
    _check_example(wilson_ci(10, 10), (0.722, 1.0))


def test_req003_not_rounded():
    # Wilson 9/10 low is 0.5958..., not rounded to a few digits
    low, high = wilson_ci(9, 10)
    assert low != round(low, 3) or high != round(high, 3)


# ---- REQ-004 ----
def test_req004_k_zero_low_is_zero():
    for n in range(1, 51):
        assert wilson_ci(0, n)[0] == 0.0


# ---- REQ-005 ----
def test_req005_k_equals_n_high_is_one():
    for n in range(1, 51):
        assert wilson_ci(n, n)[1] == 1.0


# ---- REQ-006 ----
def test_req006_bounds_ordering():
    for k, n in _all_inputs():
        low, high = wilson_ci(k, n)
        assert 0 <= low <= high <= 1, (k, n, low, high)


# ---- REQ-007 ----
def test_req007_contains_point_estimate():
    for k, n in _all_inputs():
        low, high = wilson_ci(k, n)
        assert low <= k / n <= high, (k, n, low, high)


# ---- REQ-008 ----
def test_req008_symmetry():
    for k, n in _all_inputs():
        low = wilson_ci(k, n)[0]
        mirror_high = wilson_ci(n - k, n)[1]
        assert abs(low - (1 - mirror_high)) <= 1e-12, (k, n)


# ---- REQ-009 ----
@pytest.mark.parametrize("bad", [1.0, 2.5, "3", None])
def test_req009_non_int_k(bad):
    with pytest.raises(TypeError):
        wilson_ci(bad, 10)


@pytest.mark.parametrize("bad", [10.0, 10.5, "10", None])
def test_req009_non_int_n(bad):
    with pytest.raises(TypeError):
        wilson_ci(5, bad)


def test_req009_float_k():
    with pytest.raises(TypeError):
        wilson_ci(5.0, 10)


# ---- REQ-010 ----
@pytest.mark.parametrize("bad", [True, False])
def test_req010_bool_k(bad):
    with pytest.raises(TypeError):
        wilson_ci(bad, 10)


@pytest.mark.parametrize("bad", [True])
def test_req010_bool_n(bad):
    with pytest.raises(TypeError):
        wilson_ci(0, bad)


# ---- REQ-011 ----
@pytest.mark.parametrize("n", [0, -1, -10])
def test_req011_n_not_positive(n):
    with pytest.raises(ValueError):
        wilson_ci(0, n)


def test_req011_example_5_0():
    with pytest.raises(ValueError):
        wilson_ci(5, 0)


# ---- REQ-012 ----
@pytest.mark.parametrize("k", [-1, -5, -100])
def test_req012_k_negative(k):
    with pytest.raises(ValueError):
        wilson_ci(k, 10)


# ---- REQ-013 ----
@pytest.mark.parametrize("k,n", [(11, 10), (2, 1), (51, 50)])
def test_req013_k_greater_than_n(k, n):
    with pytest.raises(ValueError):
        wilson_ci(k, n)


def test_req013_example_6_5():
    with pytest.raises(ValueError):
        wilson_ci(6, 5)


# ---- REQ-014 ----
@pytest.mark.parametrize("z", [0, 0.0, -1.0, -1.96])
def test_req014_z_not_positive(z):
    with pytest.raises(ValueError):
        wilson_ci(5, 10, z)
