"""REQ 覆蓋閘門自己的測試：不呼叫 API，直接餵 orchestrate.req_gate()。

放在 gate_tests/ 而不是 tests/：tests/ 是測試者的地盤，閘門的驗證不能讓它看到或改到。
輸入都從 git 歷史裡固定的 commit 取，所以結果不會因為之後重跑測試者而改變。

執行：.venv/bin/python -m pytest gate_tests
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import orchestrate  # noqa: E402

SPEC_COMMIT = "be649b8"         # feat: 新增 REQ-ID 覆蓋閘門（REQ-001…014）
TESTS_1126_COMMIT = "5d39448"   # 11-26 凍結的測試（沒有 REQ 編號）
TESTS_1204_COMMIT = "f8d5876"   # 12-04 凍結的測試（run 20261204-105151）
ALL_REQS = [f"REQ-{i:03d}" for i in range(1, 15)]


def show(commit, path):
    return subprocess.run(
        ["git", "show", f"{commit}:{path}"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout


def gate(test_source):
    reqs, spec_problems = orchestrate.spec_reqs(show(SPEC_COMMIT, "spec.md"))
    assert spec_problems == []
    assert reqs == ALL_REQS
    return orchestrate.req_gate(reqs, orchestrate.test_function_names(test_source))


def source_1204():
    return show(TESTS_1204_COMMIT, "tests/test_wilson.py")


def test_frozen_1204_tests_pass():
    coverage, problems = gate(source_1204())
    assert problems == []
    assert all(coverage[r] for r in ALL_REQS)


def test_1126_tests_blocked_all_reqs_uncovered():
    _, problems = gate(show(TESTS_1126_COMMIT, "tests/test_wilson.py"))
    assert "沒有測試的 REQ：" + ", ".join(ALL_REQS) in problems


def test_deleting_req014_tests_blocked():
    source = source_1204()
    start = source.index("# ---- REQ-014 ----")
    source = source[:start]  # REQ-014 是檔案最後一段
    assert "test_req014" not in source
    coverage, problems = gate(source)
    assert problems == ["沒有測試的 REQ：REQ-014"]
    assert coverage["REQ-014"] == []


def test_relabeling_req014_test_as_req006_blocked():
    source = source_1204()
    assert source.count("def test_req014_") == 1
    source = source.replace("def test_req014_", "def test_req006_")
    coverage, problems = gate(source)
    assert problems == ["沒有測試的 REQ：REQ-014"]
    assert "test_req006_z_not_positive" in coverage["REQ-006"]
