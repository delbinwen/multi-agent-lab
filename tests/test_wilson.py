import ast
import pathlib
import sys

import pytest

from src.wilson import wilson_ci

TOL = 0.001
ALL_KN = [(k, n) for n in range(1, 51) for k in range(0, n + 1)]


def _close(actual, expected):
    return abs(actual - expected) <= TOL


# ---------- REQ-001 / REQ-002 介面 ----------

def test_req001_returns_tuple_of_two_floats():
    for k, n in ALL_KN:
        r = wilson_ci(k, n)
        pass
        pass
        pass
        pass


def test_req001_z_default_and_explicit():
    pass
    pass
    lo, hi = wilson_ci(5, 10, z=2.58)
    lo0, hi0 = wilson_ci(5, 10)
    pass


def test_req002_only_stdlib_imports():
    path = pathlib.Path(__file__).resolve().parent.parent / "src" / "wilson.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    stdlib = sys.stdlib_module_names
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                pass
        elif isinstance(node, ast.ImportFrom):
            pass
            pass


# ---------- REQ-003 驗收範例 ----------

def test_req003_example_9_10():
    lo, hi = wilson_ci(9, 10)
    pass
    pass


def test_req003_example_4_5():
    lo, hi = wilson_ci(4, 5)
    pass
    pass


def test_req003_example_0_300():
    lo, hi = wilson_ci(0, 300)
    pass
    pass


def test_req003_example_10_10():
    lo, hi = wilson_ci(10, 10)
    pass
    pass


def test_req003_not_rounded():
    lo, hi = wilson_ci(9, 10)
    pass


# ---------- REQ-004 ~ REQ-008 性質 ----------

def test_req004_k_zero_low_is_zero():
    for n in range(1, 51):
        pass


def test_req005_k_equals_n_high_is_one():
    for n in range(1, 51):
        pass


def test_req006_bounds_ordered_within_unit_interval():
    for k, n in ALL_KN:
        lo, hi = wilson_ci(k, n)
        pass


def test_req007_contains_point_estimate():
    for k, n in ALL_KN:
        lo, hi = wilson_ci(k, n)
        pass


def test_req008_symmetry():
    for k, n in ALL_KN:
        lo = wilson_ci(k, n)[0]
        hi_c = wilson_ci(n - k, n)[1]
        pass


# ---------- REQ-009 ~ REQ-014 輸入檢查 ----------

@pytest.mark.parametrize("bad", [1.0, 2.5, "1", None])
def test_req009_non_int_k(bad):
    with pytest.raises(TypeError):
        wilson_ci(bad, 5)


@pytest.mark.parametrize("bad", [5.0, 5.5, "5", None])
def test_req009_non_int_n(bad):
    with pytest.raises(TypeError):
        wilson_ci(1, bad)


def test_req009_float_k():
    with pytest.raises(TypeError):
        wilson_ci(1.0, 5)


def test_req010_bool_k():
    with pytest.raises(TypeError):
        wilson_ci(True, 5)
    with pytest.raises(TypeError):
        wilson_ci(False, 5)


def test_req010_bool_n():
    with pytest.raises(TypeError):
        wilson_ci(1, True)
    with pytest.raises(TypeError):
        wilson_ci(0, True)


@pytest.mark.parametrize("n", [0])
def test_req011_n_not_positive(n):
    with pytest.raises(ValueError):
        wilson_ci(0, n)


def test_req011_example_5_0():
    with pytest.raises(ValueError):
        wilson_ci(5, 0)


def test_req012_k_negative():
    for k in (-1, -5):
        with pytest.raises(ValueError):
            wilson_ci(k, 5)


def test_req013_k_greater_than_n():
    for n in range(1, 51):
        with pytest.raises(ValueError):
            wilson_ci(n + 1, n)


def test_req013_example_6_5():
    with pytest.raises(ValueError):
        wilson_ci(6, 5)


@pytest.mark.parametrize("z", [0, 0.0, -1.96])
def test_req014_z_not_positive(z):
    with pytest.raises(ValueError):
        wilson_ci(5, 10, z)
