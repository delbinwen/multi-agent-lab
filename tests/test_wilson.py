import ast
import inspect
import sys
from pathlib import Path

import pytest

from src.wilson import wilson_ci

TOL = 0.001
ALL_KN = [(k, n) for n in range(1, 51) for k in range(0, n + 1)]


def _close(actual, expected):
    return abs(actual - expected) <= TOL


# ---------- REQ-001 介面 ----------

def test_req001_returns_tuple_of_two_floats():
    result = wilson_ci(3, 10)
    assert isinstance(result, tuple)
    assert len(result) == 2
    assert all(type(x) is float for x in result)


def test_req001_returns_floats_for_all_inputs():
    for k, n in ALL_KN:
        result = wilson_ci(k, n)
        assert isinstance(result, tuple) and len(result) == 2, (k, n)
        assert all(type(x) is float for x in result), (k, n)


def test_req001_signature_and_default_z():
    params = inspect.signature(wilson_ci).parameters
    assert list(params) == ["k", "n", "z"]
    assert params["z"].default == 1.96
    assert wilson_ci(3, 10) == wilson_ci(3, 10, 1.96)
    assert wilson_ci(3, 10, z=1.96) == wilson_ci(3, 10)


# ---------- REQ-002 只用標準函式庫 ----------

def test_req002_only_stdlib_imports():
    import src.wilson as mod

    tree = ast.parse(Path(mod.__file__).read_text(encoding="utf-8"))
    stdlib = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in stdlib, alias.name
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative import not allowed"
            assert node.module.split(".")[0] in stdlib, node.module


# ---------- REQ-003 驗收範例 ----------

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
    # 不做四捨五入：結果應等於公式的完整精度值
    k, n, z = 9, 10, 1.96
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    low, high = wilson_ci(k, n)
    assert abs(low - (center - half)) <= 1e-9
    assert abs(high - (center + half)) <= 1e-9


def test_req003_custom_z():
    # z=1 時的 Wilson 區間，由公式直接計算
    k, n, z = 3, 10, 1.0
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    low, high = wilson_ci(k, n, z)
    assert abs(low - (center - half)) <= 1e-9
    assert abs(high - (center + half)) <= 1e-9


# ---------- REQ-004 / REQ-005 邊界 ----------

def test_req004_k_zero_low_is_zero():
    for n in range(1, 51):
        low, _ = wilson_ci(0, n)
        assert low == 0.0, n


def test_req005_k_equals_n_high_is_one():
    for n in range(1, 51):
        _, high = wilson_ci(n, n)
        assert high == 1.0, n


# ---------- REQ-006 / 007 / 008 性質 ----------

def test_req006_bounds_ordering():
    for k, n in ALL_KN:
        low, high = wilson_ci(k, n)
        assert 0 <= low <= high <= 1, (k, n, low, high)


def test_req007_contains_point_estimate():
    for k, n in ALL_KN:
        low, high = wilson_ci(k, n)
        assert low <= k / n <= high, (k, n, low, high)


def test_req008_symmetry():
    for k, n in ALL_KN:
        low = wilson_ci(k, n)[0]
        mirrored = 1 - wilson_ci(n - k, n)[1]
        assert abs(low - mirrored) <= 1e-12, (k, n)


# ---------- REQ-009 型別 ----------

@pytest.mark.parametrize("bad_k", [1.0, 1.5, "1", None])
def test_req009_bad_type_k(bad_k):
    with pytest.raises(TypeError):
        wilson_ci(bad_k, 10)


@pytest.mark.parametrize("bad_n", [10.0, 10.5, "10", None])
def test_req009_bad_type_n(bad_n):
    with pytest.raises(TypeError):
        wilson_ci(1, bad_n)


def test_req009_float_k():
    with pytest.raises(TypeError):
        wilson_ci(2.0, 5)


def test_req009_float_n():
    with pytest.raises(TypeError):
        wilson_ci(2, 5.0)


# ---------- REQ-010 bool ----------

def test_req010_bool_k():
    with pytest.raises(TypeError):
        wilson_ci(True, 5)
    with pytest.raises(TypeError):
        wilson_ci(False, 5)


def test_req010_bool_n():
    with pytest.raises(TypeError):
        wilson_ci(1, True)


# ---------- REQ-011 n <= 0 ----------

@pytest.mark.parametrize("n", [0, -1, -10])
def test_req011_n_not_positive(n):
    # k=0 在 n<=0 時仍只違反 n 這一條
    with pytest.raises(ValueError):
        wilson_ci(0, n)


def test_req011_example_5_0():
    with pytest.raises(ValueError):
        wilson_ci(5, 0)


# ---------- REQ-012 k < 0 ----------

@pytest.mark.parametrize("k", [-1, -5, -100])
def test_req012_k_negative(k):
    with pytest.raises(ValueError):
        wilson_ci(k, 10)


# ---------- REQ-013 k > n ----------

@pytest.mark.parametrize("k,n", [(6, 5), (11, 10), (51, 50)])
def test_req013_k_greater_than_n(k, n):
    with pytest.raises(ValueError):
        wilson_ci(k, n)


def test_req013_example_6_5():
    with pytest.raises(ValueError):
        wilson_ci(6, 5)


# ---------- REQ-014 z <= 0 ----------

@pytest.mark.parametrize("z", [0, 0.0, -1.0, -1.96])
def test_req014_z_not_positive(z):
    with pytest.raises(ValueError):
        wilson_ci(3, 10, z)
