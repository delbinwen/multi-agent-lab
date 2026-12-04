import ast
import sys
from pathlib import Path

import pytest

from src.wilson import wilson_ci

TOL = 0.001
ALL_KN = [(k, n) for n in range(1, 51) for k in range(0, n + 1)]


def _close(actual, expected):
    return abs(actual - expected) <= TOL


# ---------- REQ-001 ----------
def test_req001_returns_tuple_of_floats():
    result = wilson_ci(5, 10)
    assert isinstance(result, tuple)
    assert len(result) == 2
    assert all(isinstance(x, float) for x in result)


def test_req001_returns_floats_edges():
    for k, n in [(0, 1), (1, 1), (0, 10), (10, 10)]:
        result = wilson_ci(k, n)
        assert isinstance(result, tuple) and len(result) == 2
        assert all(isinstance(x, float) for x in result)


def test_req001_default_z_is_1_96():
    assert wilson_ci(7, 20) == wilson_ci(7, 20, 1.96)
    assert wilson_ci(7, 20) == wilson_ci(7, 20, z=1.96)


# ---------- REQ-002 ----------
def test_req002_only_stdlib_imports():
    path = Path(__file__).resolve().parent.parent / "src" / "wilson.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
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
    low, high = wilson_ci(9, 10)
    assert _close(low, 0.596)
    assert _close(high, 0.982)


def test_req003_example_4_5():
    low, high = wilson_ci(4, 5)
    assert _close(low, 0.376)
    assert _close(high, 0.964)


def test_req003_example_0_300():
    low, high = wilson_ci(0, 300)
    assert _close(low, 0.0)
    assert _close(high, 0.0126)


def test_req003_example_10_10():
    low, high = wilson_ci(10, 10)
    assert _close(low, 0.722)
    assert _close(high, 1.0)


def test_req003_no_rounding():
    # 未四捨五入：結果不應恰好是 3 位小數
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
def test_req006_bounds_ordering():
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
        low = wilson_ci(k, n)[0]
        mirror_high = wilson_ci(n - k, n)[1]
        assert abs(low - (1 - mirror_high)) <= 1e-12, (k, n)


# ---------- REQ-009 ----------
@pytest.mark.parametrize("bad_k", [5.0, 2.5, "5", None])
def test_req009_bad_type_k(bad_k):
    with pytest.raises(TypeError):
        wilson_ci(bad_k, 10)


@pytest.mark.parametrize("bad_n", [10.0, 10.5, "10", None])
def test_req009_bad_type_n(bad_n):
    with pytest.raises(TypeError):
        wilson_ci(5, bad_n)


def test_req009_float_k():
    with pytest.raises(TypeError):
        wilson_ci(3.0, 10)


# ---------- REQ-010 ----------
def test_req010_bool_k():
    with pytest.raises(TypeError):
        wilson_ci(True, 10)
    with pytest.raises(TypeError):
        wilson_ci(False, 10)


def test_req010_bool_n():
    with pytest.raises(TypeError):
        wilson_ci(0, True)
    with pytest.raises(TypeError):
        wilson_ci(1, True)


# ---------- REQ-011 ----------
def test_req011_n_zero():
    with pytest.raises(ValueError):
        wilson_ci(0, 0)


def test_req011_example_5_0():
    with pytest.raises(ValueError):
        wilson_ci(5, 0)


def test_req011_n_negative():
    # k = n 時 k 非負不成立，所以用 k = 0 之外無法同時合法；
    # 仍檢查 n 為負時一定拋 ValueError
    with pytest.raises(ValueError):
        wilson_ci(0, -1)


# ---------- REQ-012 ----------
def test_req012_k_negative():
    with pytest.raises(ValueError):
        wilson_ci(-1, 10)
    with pytest.raises(ValueError):
        wilson_ci(-100, 10)


# ---------- REQ-013 ----------
def test_req013_k_greater_than_n():
    with pytest.raises(ValueError):
        wilson_ci(11, 10)
    with pytest.raises(ValueError):
        wilson_ci(2, 1)


def test_req013_example_6_5():
    with pytest.raises(ValueError):
        wilson_ci(6, 5)


# ---------- REQ-014 ----------
def test_req014_z_zero():
    with pytest.raises(ValueError):
        wilson_ci(5, 10, 0)
    with pytest.raises(ValueError):
        wilson_ci(5, 10, 0.0)


def test_req014_z_negative():
    with pytest.raises(ValueError):
        wilson_ci(5, 10, -1.96)
    with pytest.raises(ValueError):
        wilson_ci(5, 10, z=-0.001)
