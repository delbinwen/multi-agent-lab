import ast
import inspect
import sys
from pathlib import Path

import pytest

from src.wilson import wilson_ci
import src.wilson as wilson_module

TOL = 0.001
ALL_CASES = [(k, n) for n in range(1, 51) for k in range(0, n + 1)]


def _close(actual, expected):
    return abs(actual[0] - expected[0]) <= TOL and abs(actual[1] - expected[1]) <= TOL


# ---------- REQ-001 ----------
def test_req001_return_type():
    result = wilson_ci(5, 10)
    assert isinstance(result, tuple)
    assert len(result) == 2
    assert all(type(x) is float for x in result)


def test_req001_return_type_edges():
    for k, n in [(0, 1), (1, 1), (0, 50), (50, 50)]:
        result = wilson_ci(k, n)
        assert isinstance(result, tuple) and len(result) == 2
        assert all(type(x) is float for x in result)


def test_req001_default_z():
    sig = inspect.signature(wilson_ci)
    assert list(sig.parameters) == ["k", "n", "z"]
    assert sig.parameters["z"].default == 1.96
    assert wilson_ci(5, 10) == wilson_ci(5, 10, 1.96)
    assert wilson_ci(5, 10) == wilson_ci(5, 10, z=1.96)


def test_req001_custom_z_changes_width():
    lo1, hi1 = wilson_ci(5, 10, 1.0)
    lo2, hi2 = wilson_ci(5, 10, 3.0)
    assert (hi2 - lo2) > (hi1 - lo1)


# ---------- REQ-002 ----------
def test_req002_stdlib_only():
    source = Path(wilson_module.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    stdlib = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in stdlib, alias.name
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative import not allowed"
            assert node.module.split(".")[0] in stdlib, node.module


# ---------- REQ-003 ----------
def test_req003_example_9_10():
    assert _close(wilson_ci(9, 10), (0.596, 0.982))


def test_req003_example_4_5():
    assert _close(wilson_ci(4, 5), (0.376, 0.964))


def test_req003_example_0_300():
    assert _close(wilson_ci(0, 300), (0.0, 0.0126))


def test_req003_example_10_10():
    assert _close(wilson_ci(10, 10), (0.722, 1.0))


def test_req003_no_rounding():
    # Unrounded result should match the closed-form formula tightly.
    k, n, z = 9, 10, 1.96
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    lo, hi = wilson_ci(k, n)
    assert abs(lo - (center - half)) <= 1e-9
    assert abs(hi - (center + half)) <= 1e-9


# ---------- REQ-004 ----------
def test_req004_k_zero_low_is_zero():
    for n in range(1, 51):
        assert wilson_ci(0, n)[0] == 0.0


# ---------- REQ-005 ----------
def test_req005_k_equals_n_high_is_one():
    for n in range(1, 51):
        assert wilson_ci(n, n)[1] == 1.0


# ---------- REQ-006 ----------
def test_req006_bounds_ordered_in_unit_interval():
    for k, n in ALL_CASES:
        low, high = wilson_ci(k, n)
        assert 0 <= low <= high <= 1, (k, n, low, high)


# ---------- REQ-007 ----------
def test_req007_contains_point_estimate():
    for k, n in ALL_CASES:
        low, high = wilson_ci(k, n)
        assert low <= k / n <= high, (k, n, low, high)


# ---------- REQ-008 ----------
def test_req008_symmetry():
    for k, n in ALL_CASES:
        low = wilson_ci(k, n)[0]
        mirrored = 1 - wilson_ci(n - k, n)[1]
        assert abs(low - mirrored) <= 1e-12, (k, n)


# ---------- REQ-009 ----------
@pytest.mark.parametrize("bad", [5.0, "5", None, 5.5, [5]])
def test_req009_non_int_k(bad):
    with pytest.raises(TypeError):
        wilson_ci(bad, 10)


@pytest.mark.parametrize("bad", [10.0, "10", None, 10.5, [10]])
def test_req009_non_int_n(bad):
    with pytest.raises(TypeError):
        wilson_ci(5, bad)


def test_req009_float_k():
    with pytest.raises(TypeError):
        wilson_ci(3.0, 10)


# ---------- REQ-010 ----------
@pytest.mark.parametrize("bad", [True, False])
def test_req010_bool_k(bad):
    with pytest.raises(TypeError):
        wilson_ci(bad, 10)


@pytest.mark.parametrize("bad", [True, False])
def test_req010_bool_n(bad):
    with pytest.raises(TypeError):
        wilson_ci(0, bad)


# ---------- REQ-011 ----------
def test_req011_n_zero():
    with pytest.raises(ValueError):
        wilson_ci(0, 0)


def test_req011_n_negative():
    for n in (-1, -10):
        with pytest.raises(ValueError):
            wilson_ci(0, n)


def test_req011_example_5_0():
    with pytest.raises(ValueError):
        wilson_ci(5, 0)


# ---------- REQ-012 ----------
def test_req012_k_negative():
    for k in (-1, -5):
        with pytest.raises(ValueError):
            wilson_ci(k, 10)


# ---------- REQ-013 ----------
def test_req013_k_greater_than_n():
    for k, n in [(11, 10), (2, 1), (51, 50)]:
        with pytest.raises(ValueError):
            wilson_ci(k, n)


def test_req013_example_6_5():
    with pytest.raises(ValueError):
        wilson_ci(6, 5)


# ---------- REQ-014 ----------
@pytest.mark.parametrize("z", [0, 0.0, -1.0, -1.96])
def test_req014_z_non_positive(z):
    with pytest.raises(ValueError):
        wilson_ci(5, 10, z)
