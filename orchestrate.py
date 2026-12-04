#!/usr/bin/env python3
"""編排器骨架：測試者寫測試 → 用 git status 檢查權限 → REQ 覆蓋閘門 → 凍結測試 → 寫 manifest。"""
import ast
import hashlib
import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

TESTER_PROMPT = """你是測試者。讀 spec.md，在 tests/test_wilson.py 寫 pytest 測試。
spec.md 的每條 REQ-NNN 至少寫一個測試，函式名稱以 test_reqNNN_ 開頭（例如 test_req009_float_k）。
所有測試函式都要帶 REQ 編號，不要寫沒有編號的測試。
驗收範例表的每一列各寫一個測試，函式名稱用表格裡的「測試名稱」。
「任何合法輸入」的需求在 n=1..50 的所有 k 上檢查。
從 src.wilson import wilson_ci；src/wilson.py 現在還不存在，這是正常的。
只寫 tests/ 底下的檔案。"""

TESTER_TOOLS = ["Read", "Write", "Edit"]
TESTS_FILE = "tests/test_wilson.py"
AGENT_TIMEOUT_S = 900

REQ_DEF = re.compile(r"^-\s*(REQ-\d{3})\b", re.M)  # spec 裡定義 REQ 的條列行
REQ_REF = re.compile(r"REQ-\d{3}")
TEST_TAGS = re.compile(r"^test_((?:req\d{3}_)+)")  # test_req003_req004_xxx → 003, 004


def git(*args):
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, check=True
    ).stdout


def changed_paths():
    """git status --porcelain --untracked-files=all 列出的所有路徑。

    加 -z 只改輸出格式（NUL 分隔、路徑不加引號），內容相同。
    rename/copy 的新舊路徑都算進去。
    """
    out = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all", "-z"],
        capture_output=True, check=True,
    ).stdout.decode()
    fields = out.split("\0")
    paths = []
    i = 0
    while i < len(fields):
        entry = fields[i]
        i += 1
        if not entry:
            continue
        status, path = entry[:2], entry[3:]
        paths.append(path)
        if status[0] in "RC":  # -z 下 rename 的舊路徑是下一個欄位
            paths.append(fields[i])
            i += 1
    return paths


def call_agent(role, prompt, allowed_tools):
    cmd = [
        "claude", "-p", prompt,
        "--output-format", "json",
        "--model", "sonnet",
        "--restricted",
        "--safe-mode",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--tools", ",".join(allowed_tools),
        "--allowedTools=" + ",".join(allowed_tools),
        "--permission-mode", "acceptEdits",
        "--max-budget-usd", "0.50",
    ]
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True,
            stdin=subprocess.DEVNULL, timeout=AGENT_TIMEOUT_S,
        )
        returncode, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as e:
        out = e.stdout or ""
        stdout = out.decode() if isinstance(out, bytes) else out
        returncode, stderr = None, f"timeout after {AGENT_TIMEOUT_S}s"
    return {
        "role": role,
        "duration_s": round(time.monotonic() - start, 1),
        "returncode": returncode,
        "stdout": stdout,
        "stderr": stderr,
    }


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_manifest(run_dir, data):
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "manifest.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    )


def token_stats(raw):
    """從 claude JSON 輸出取 model 與總輸入 token（input + cache 建立 + cache 讀取）。"""
    usage = raw.get("usage") or {}
    input_tokens = sum(
        usage.get(k) or 0
        for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    ) if usage else None
    model_usage = raw.get("modelUsage") or {}
    input_tokens_model_usage = sum(
        (m.get("inputTokens") or 0)
        + (m.get("cacheCreationInputTokens") or 0)
        + (m.get("cacheReadInputTokens") or 0)
        for m in model_usage.values()
    ) if model_usage else None
    model = ",".join(sorted(model_usage)) or None
    return model, input_tokens, input_tokens_model_usage


def spec_reqs(spec_text):
    """回傳 spec 定義的 REQ 編號（依出現順序）與 spec 本身的問題。"""
    defined = REQ_DEF.findall(spec_text)
    problems = []
    if not defined:
        problems.append("spec 沒有定義任何 REQ")
    dupes = sorted({r for r in defined if defined.count(r) > 1})
    if dupes:
        problems.append("REQ 重複定義：" + ", ".join(dupes))
    undefined = sorted(set(REQ_REF.findall(spec_text)) - set(defined))
    if undefined:
        problems.append("引用了未定義的 REQ：" + ", ".join(undefined))
    return list(dict.fromkeys(defined)), problems


def test_function_names(source):
    """用 ast 列出 pytest 會收集的測試名稱（不執行測試檔）。

    頂層 test* 函式，加上 Test* 類別裡的 test* 方法（記成 Class::method）。
    """
    names = []
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            names.append(node.name)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            names += [
                f"{node.name}::{m.name}" for m in node.body
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name.startswith("test")
            ]
    return names


def req_gate(reqs, test_names):
    """每條 REQ 至少一個測試；每個測試都要帶已定義的 REQ 編號。"""
    coverage = {r: [] for r in reqs}
    problems = []
    untagged, unknown = [], []
    for full in test_names:
        m = TEST_TAGS.match(full.split("::")[-1])
        if not m:
            untagged.append(full)
            continue
        for num in re.findall(r"\d{3}", m.group(1)):
            req = f"REQ-{num}"
            if req in coverage:
                coverage[req].append(full)
            else:
                unknown.append(f"{full}（{req}）")
    dupes = sorted({t for t in test_names if test_names.count(t) > 1})
    missing = [r for r, tests in coverage.items() if not tests]
    if missing:
        problems.append("沒有測試的 REQ：" + ", ".join(missing))
    if untagged:
        problems.append("沒帶 REQ 編號的測試：" + ", ".join(untagged))
    if unknown:
        problems.append("引用了 spec 沒有的 REQ：" + ", ".join(unknown))
    if dupes:
        problems.append("同名測試（後面的會蓋掉前面的）：" + ", ".join(dupes))
    return coverage, problems


def commit_run(run_dir, result):
    """只 commit runs/<run_id>；用 pathspec 限定，工作區其他檔案不碰。"""
    git("add", "--", str(run_dir))
    git("commit", "-m", f"run {run_dir.name}: {result}", "--", str(run_dir))


def main(spec_path):
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = Path("runs") / run_id

    # 1. 工作區必須乾淨
    dirty = changed_paths()
    if dirty:
        print("中止：工作區不乾淨，以下檔案有變更：")
        for p in dirty:
            print("  " + p)
        return 1

    # 1b. spec 的 REQ 編號必須完整，否則連測試者都不用叫
    reqs, spec_problems = spec_reqs(Path(spec_path).read_text())
    if spec_problems:
        print("中止：spec 有問題：" + "；".join(spec_problems))
        return 1

    manifest = {
        "run_id": run_id,
        "commit_before": git("rev-parse", "HEAD").strip(),
        "spec_sha256": sha256(spec_path),
        "steps": [],
        "tests_sha256": None,
        "req_coverage": None,
        "result": "failed",
    }

    # 2. 測試者
    r = call_agent("tester", TESTER_PROMPT, TESTER_TOOLS)

    # 3. 先取 git status，再寫任何 run 檔案，避免把自己的輸出算進去
    changed = changed_paths()
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "tester_raw.json").write_text(r["stdout"])
    try:
        raw = json.loads(r["stdout"])
    except ValueError:
        raw = {}
    model, input_tokens, input_tokens_model_usage = token_stats(raw)

    problems = []
    outside = [p for p in changed if not p.startswith("tests/")]
    if outside:
        problems.append("改到 tests/ 以外的檔案：" + ", ".join(outside))
    if r["returncode"] != 0 or raw.get("is_error"):
        detail = raw.get("subtype") or ""
        if raw.get("errors"):
            detail += " " + "; ".join(map(str, raw["errors"]))
        detail = detail.strip() or r["stderr"][-500:] or r["stdout"][-500:]
        problems.append(f"claude 結束碼 {r['returncode']}：{detail}")
    if TESTS_FILE not in changed:
        problems.append(f"沒有產生 {TESTS_FILE}")

    # REQ 覆蓋閘門
    if Path(TESTS_FILE).is_file():
        try:
            names = test_function_names(Path(TESTS_FILE).read_text())
        except SyntaxError as e:
            problems.append(f"{TESTS_FILE} 語法錯誤：{e}")
        else:
            coverage, gate_problems = req_gate(reqs, names)
            manifest["req_coverage"] = coverage
            problems += gate_problems

    manifest["steps"].append({
        "role": "tester",
        "model": model,
        "duration_s": r["duration_s"],
        "cost_usd": raw.get("total_cost_usd"),
        "input_tokens": input_tokens,
        "input_tokens_model_usage": input_tokens_model_usage,
        "changed_files": changed,
        "ok": not problems,
        "reason": "；".join(problems) or None,
    })

    if problems:
        write_manifest(run_dir, manifest)
        commit_run(run_dir, manifest["result"])
        print("測試者這一步失敗：" + "；".join(problems))
        print(f"manifest：{run_dir / 'manifest.json'}")
        return 1

    # 4. 凍結測試
    git("add", "tests/")
    git("commit", "-m", "tester: freeze tests")
    manifest["tests_sha256"] = sha256(TESTS_FILE)
    manifest["result"] = "tests_frozen"

    # 5. manifest
    write_manifest(run_dir, manifest)
    commit_run(run_dir, manifest["result"])
    print(f"測試已凍結（{manifest['tests_sha256'][:12]}），manifest：{run_dir / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("用法：orchestrate.py <spec.md>")
    sys.exit(main(sys.argv[1]))
