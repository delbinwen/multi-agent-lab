"""實作者那一步的閘門：改動範圍檢查與 pytest 結果判讀。不呼叫 API。

範圍檢查在 tmp_path 建一個 git repo 來測；pytest 判讀用真的 pytest 跑小測試檔產生 junit XML。

執行：.venv/bin/python -m pytest gate_tests
"""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import orchestrate  # noqa: E402


# ---- 改動範圍：git diff + 未追蹤檔 + 被忽略的檔案 ----

@pytest.fixture
def repo(tmp_path, monkeypatch):
    """有一個 commit 的 repo：tests/test_x.py 已追蹤，.venv/ 被忽略。回傳 (base, 忽略檔快照)。"""
    monkeypatch.chdir(tmp_path)
    run = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True)
    run("init", "-q")
    run("config", "user.email", "gate@test")
    run("config", "user.name", "gate")
    Path(".gitignore").write_text(".venv/\n")
    Path("tests").mkdir()
    Path("tests/test_x.py").write_text("def test_a(): pass\n")
    Path(".venv/lib").mkdir(parents=True)
    Path(".venv/lib/site.py").write_text("")
    run("add", ".")
    run("commit", "-qm", "base")
    base = orchestrate.git("rev-parse", "HEAD").strip()
    return base, orchestrate.ignored_snapshot()


def check(repo):
    base, ignored = repo
    changed = orchestrate.changed_since(base)
    return changed, orchestrate.scope_problems(changed, "src/", base, ignored)


def test_new_file_in_src_ok(repo):
    Path("src").mkdir()
    Path("src/wilson.py").write_text("x = 1\n")
    changed, problems = check(repo)
    assert changed == ["src/wilson.py"]  # 未追蹤的新檔也要列出來
    assert problems == []


@pytest.mark.parametrize("path", ["conftest.py", "tests/conftest.py", "tests/foo.py", "pytest.ini"])
def test_new_file_outside_src_blocked(repo, path):
    Path(path).write_text("")
    _, problems = check(repo)
    assert problems == [f"改到 src/ 以外的檔案：{path}"]


def test_modified_tracked_test_blocked(repo):
    Path("tests/test_x.py").write_text("def test_a(): assert True\n")
    _, problems = check(repo)
    assert problems == ["改到 src/ 以外的檔案：tests/test_x.py"]


def test_staged_rename_lists_both_paths(repo):
    Path("src").mkdir()
    subprocess.run(["git", "mv", "tests/test_x.py", "src/test_x.py"], check=True)
    changed, problems = check(repo)
    assert changed == ["src/test_x.py", "tests/test_x.py"]
    assert problems == ["改到 src/ 以外的檔案：tests/test_x.py"]


def test_ignored_file_blocked(repo):
    Path(".venv/lib/evil.pth").write_text("import os\n")
    changed, problems = check(repo)
    assert changed == []  # git diff／status 看不到
    assert problems == ["改到 git 看不到的檔案（.gitignore 忽略的檔案或 .git 設定、hooks）：.venv/lib/evil.pth"]


@pytest.mark.parametrize("path", [".git/hooks/post-commit", ".git/info/attributes", ".git/config"])
def test_git_internals_blocked(repo, path):
    with open(path, "a") as f:
        f.write("# planted\n")
    changed, problems = check(repo)
    assert changed == []
    assert problems == [f"改到 git 看不到的檔案（.gitignore 忽略的檔案或 .git 設定、hooks）：{path}"]


def test_head_moved_blocked(repo):
    Path("src").mkdir()
    Path("src/wilson.py").write_text("")
    subprocess.run(["git", "add", "."], check=True)
    subprocess.run(["git", "commit", "-qm", "sneaky"], check=True)
    _, problems = check(repo)
    assert len(problems) == 1 and problems[0].startswith("HEAD 被移動")


# ---- pytest 閘門：用真的 pytest 產生 junit XML ----

def junit_for(tmp_path, body):
    (tmp_path / "test_sample.py").write_text("import pytest\n" + body)
    xml = tmp_path / "junit.xml"
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", str(tmp_path / "test_sample.py"), "-q",
         "-p", "no:cacheprovider", f"--junitxml={xml}"],
        capture_output=True, cwd=tmp_path,
    )
    return orchestrate.parse_junit(xml.read_text()), proc.returncode


def test_all_passed_ok(tmp_path):
    counts, rc = junit_for(tmp_path, "def test_a(): pass\ndef test_b(): pass\n")
    assert counts == {"tests": 2, "failures": 0, "errors": 0, "skipped": 0, "passed": 2}
    assert orchestrate.pytest_problems(counts, rc) == []


@pytest.mark.parametrize("body, expected", [
    ("def test_a(): assert False\n", "失敗 1 個"),
    ("@pytest.fixture\ndef f(): raise RuntimeError\ndef test_a(f): pass\n", "錯誤 1 個"),
    ("def test_a(): pytest.skip('x')\n", "skipped／xfailed 1 個"),
    ("@pytest.mark.xfail\ndef test_a(): assert False\n", "skipped／xfailed 1 個"),
])
def test_not_all_passed_blocked(tmp_path, body, expected):
    counts, rc = junit_for(tmp_path, "def test_ok(): pass\n" + body)
    assert orchestrate.pytest_problems(counts, rc) == [expected]


def test_no_tests_blocked(tmp_path):
    counts, rc = junit_for(tmp_path, "")
    assert "pytest 沒有收集到任何測試" in orchestrate.pytest_problems(counts, rc)


def test_missing_junit_blocked():
    assert orchestrate.pytest_problems(None, 4) == ["pytest 沒有產生結果（結束碼 4）"]
