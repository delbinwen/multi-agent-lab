"""budget_proxy 估算函式的測試：不連網，直接餵 budget_proxy.check_budget()。

執行：.venv/bin/python -m pytest gate_tests
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import budget_proxy  # noqa: E402

LIMIT = budget_proxy.DEFAULT_MAX_TOKENS


def body_of_size(n_chars, max_tokens=1024):
    """組一個 messages request，讓估算用的 JSON 剛好 n_chars 個 ASCII 字元。"""
    body = {"model": "claude-sonnet-5-5", "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": ""}]}
    overhead = len(json.dumps({k: body.get(k) for k in ("system", "messages", "tools")}))
    body["messages"][0]["content"] = "x" * (n_chars - overhead)
    return body


def test_300k_chars_blocked():
    est_input, max_tokens, est_total, allowed = budget_proxy.check_budget(body_of_size(300_000), LIMIT)
    assert est_input == 100_000
    assert est_total == 100_000 + 1024
    assert not allowed


def test_1k_chars_forwarded():
    est_input, max_tokens, est_total, allowed = budget_proxy.check_budget(body_of_size(1_000), LIMIT)
    assert est_input == 334  # ceil(1000 / 3)
    assert est_total == 334 + 1024
    assert allowed


def test_max_tokens_counts_toward_limit():
    # input 很小，但 max_tokens 本身就超過上限
    *_, allowed = budget_proxy.check_budget(body_of_size(1_000, max_tokens=LIMIT), LIMIT)
    assert not allowed


def test_estimate_counts_utf8_bytes():
    # ensure_ascii=False 之後中文一個字 3 bytes → 約 1 token
    body = {"max_tokens": 0, "messages": [{"role": "user", "content": "中" * 3000}]}
    est_input, _ = budget_proxy.estimate(body)
    assert est_input >= 3000


def test_unparseable_body_rejected():
    assert budget_proxy.parse_body(b"not json") is None
    assert budget_proxy.parse_body(b"") is None
    assert budget_proxy.parse_body(b"\xff\xfe") is None
    assert budget_proxy.parse_body(b'["messages"]') is None  # 不是 object
    assert budget_proxy.parse_body(b'{"max_tokens": 1}') == {"max_tokens": 1}


def test_only_post_messages_is_budgeted():
    assert budget_proxy.is_budgeted("POST", "/v1/messages")
    assert budget_proxy.is_budgeted("POST", "/v1/messages?beta=true")
    assert not budget_proxy.is_budgeted("POST", "/v1/messages/count_tokens")
    assert not budget_proxy.is_budgeted("POST", "/v1/messages/count_tokens?beta=true")
    assert not budget_proxy.is_budgeted("GET", "/v1/messages")


def test_hop_by_hop_stripped_auth_kept():
    headers = [("Connection", "keep-alive, X-Foo"), ("Keep-Alive", "timeout=5"), ("X-Foo", "1"),
               ("Transfer-Encoding", "chunked"), ("Authorization", "Bearer t"),
               ("x-api-key", "k"), ("anthropic-version", "2023-06-01")]
    kept = [n for n, _ in budget_proxy.strip_hop_by_hop(headers)]
    assert kept == ["Authorization", "x-api-key", "anthropic-version"]
