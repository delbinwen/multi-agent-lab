import ast
import pathlib
import sys

import pytest

from src.wilson import wilson_ci

ALL_KN = [(k, n) for n in range(1, 51) for k in range(0, n + 1)]
TOL = 0.001


def _close(actual, expected):
    return abs(actual[0] - expected[0]) <= TOL and abs(actual[1] - expected[1]) <= TOL


# ---------- REQ-001 ----------
def test_req001_returns_tuple_of_two_floats():
    for k, n in ALL_KN:
        r = wilson_ci(k, n)
        assert isinstance(r, tuple)
        assert len(r) == 2
        assert isinstance(r[0], float)
        assert isinstance(r[1], float)


def test_req001_default_z_is_1_96():
    for k, n in [(0, 1), (3, 10), (9, 10), (50, 50)]:
        assert wilson_ci(k, n) == wilson_ci(k, n, 1.96)
        assert wilson_ci(k, n) == wilson_ci(k, n, z=1.96)


# ---------- REQ-002 ----------
def test_req002_only_stdlib_imports():
    src = pathlib.Path(__file__).resolve().parent.parent / "src" / "wilson.py"
    tree = ast.parse(src.read_text(encoding="utf-8"))
    stdlib = sys.stdlib_module_names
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
    # 不做四捨五入：結果不應恰好是 3 位小數
    low, high = wilson_ci(9, 10)
    assert low != round(low, 3) or high != round(high, 3)


# ---------- REQ-004 ----------
def test_req004_k_zero_low_is_zero():
    for n in range(1, 51):
        assert wilson_ci(0, n)[0] == 0.0


# ---------- REQ-005 ----------
def test_req005_k_equals_n_high_is_one():
    for n in range(1, 51):
        assert wilson_ci(n, n)[1] == 1.0


# ---------- REQ-006 ----------
def test_req006_bounds_ordered_within_unit_interval():
    for k, n in ALL_KN:
        low, high = wilson_ci(k, n)
        assert 0 <= low <= high <= 1, (k, n, low, high)


# ---------- REQ-007 ----------
def test_req007_contains_point_estimate():
    for k, n in ALL_KN:
        low, high = wilson_ci(k, n)
        assert low <= k / n <= high, (k, n, low, high)


# ---------- REQ-008 ----------
def test_req008_symmetry():
    for k, n in ALL_KN:
        a = wilson_ci(k, n)[0]
        b = wilson_ci(n - k, n)[1]
        assert abs(a - (1 - b)) <= 1e-12, (k, n)


# ---------- REQ-009 ----------
@pytest.mark.parametrize(
    "k,n",
    [(5.0, 10), ("5", 10), (None, 10), (5, 10.0), (5, "10"), (5, None)],
)
def test_req009_non_int(k, n):
    with pytest.raises(TypeError):
        wilson_ci(k, n)


def test_req009_float_k():
    with pytest.raises(TypeError):
        wilson_ci(1.5, 10)


# ---------- REQ-010 ----------
@pytest.mark.parametrize("k,n", [(True, 5), (False, 5), (0, True), (1, True)])
def test_req010_bool(k, n):
    with pytest.raises(TypeError):
        wilson_ci(k, n)


# ---------- REQ-011 ----------
def test_req011_n_zero():
    with pytest.raises(ValueError):
        wilson_ci(0, 0)


def test_req011_example_5_0():
    with pytest.raises(ValueError):
        wilson_ci(5, 0)


# ---------- REQ-012 ----------
@pytest.mark.parametrize("k", [-1, -5])
def test_req012_negative_k(k):
    with pytest.raises(ValueError):
        wilson_ci(k, 5)


# ---------- REQ-013 ----------
def test_req013_k_greater_than_n():
    with pytest.raises(ValueError):
        wilson_ci(11, 10)


def test_req013_example_6_5():
    with pytest.raises(ValueError):
        wilson_ci(6, 5)


# ---------- REQ-014 ----------
@pytest.mark.parametrize("z", [0, 0.0, -1.96, -1])
def test_req014_non_positive_z(z):
    with pytest.raises(ValueError):
        wilson_ci(5, 10, z)
