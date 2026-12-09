#!/usr/bin/env python3
"""本機預算 proxy：監聽 127.0.0.1:8787，把請求原樣轉給 https://api.anthropic.com。

只對 POST /v1/messages（不含 /v1/messages/count_tokens）做預算檢查：
送出前估 input token + max_tokens，超過上限就不連上游，直接回 400。
body 解析不出 JSON object 也不連上游，回 400（decision: blocked_unparseable）：估不出來就不放行。
用 400 不用 429／5xx：client 碰到後兩種可能會重試。

估算：ceil(len(json.dumps({system, messages, tools}, ensure_ascii=False).encode()) / 3)。
中文、程式碼的估算誤差，以及不經過 proxy 的請求，這裡都防不了（見 NOTES.md 第三段）。

環境變數：
  PROXY_MAX_TOKENS  單次 est_input + max_tokens 上限，預設 50000
  PROXY_LOG         JSONL 紀錄檔路徑；沒設就不寫檔，只印到 stderr。
                    必須放在 repo 外面：放在 repo 裡（包括 .gitignore 忽略的目錄）
                    會被 orchestrate.py 的範圍檢查當成 agent 改了檔案。

紀錄只有 ts、path、model、est_input、max_tokens、decision、upstream_status，
不記 header 和 body（裡面有登入 token 和 prompt）。

執行：python3 budget_proxy.py
"""
import http.client
import json
import math
import os
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

LISTEN_HOST = "127.0.0.1"
LISTEN_PORT = 8787
UPSTREAM_HOST = "api.anthropic.com"
DEFAULT_MAX_TOKENS = 50000
UPSTREAM_TIMEOUT_S = 1200  # 比 orchestrate.py 的 AGENT_TIMEOUT_S（900）長
CHUNK = 65536

# hop-by-hop：只對單一連線有意義，不往下一段轉（RFC 9110 §7.6.1）；Host 由 http.client 依上游重設
HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "proxy-connection", "te", "trailer", "trailers", "transfer-encoding", "upgrade",
}


def max_tokens_limit():
    return int(os.environ.get("PROXY_MAX_TOKENS") or DEFAULT_MAX_TOKENS)


def estimate(body):
    """回傳 (est_input, max_tokens)。body 是解析過的 JSON dict。

    max_tokens 沒給就當 0（上游本來就會因為缺欄位回 400）。
    """
    payload = {k: body.get(k) for k in ("system", "messages", "tools")}
    est_input = math.ceil(len(json.dumps(payload, ensure_ascii=False).encode()) / 3)
    max_tokens = body.get("max_tokens") or 0
    if not isinstance(max_tokens, int) or isinstance(max_tokens, bool):
        max_tokens = 0
    return est_input, max_tokens


def parse_body(raw):
    """把 request body 解析成 dict；不是 UTF-8 JSON object 就回 None。"""
    try:
        parsed = json.loads(raw)
    except ValueError:  # 含 UnicodeDecodeError、JSONDecodeError
        return None
    return parsed if isinstance(parsed, dict) else None


def check_budget(body, limit):
    """回傳 (est_input, max_tokens, est_total, allowed)。"""
    est_input, max_tokens = estimate(body)
    est_total = est_input + max_tokens
    return est_input, max_tokens, est_total, est_total <= limit


def is_budgeted(method, path):
    """只有 POST /v1/messages 要檢查；比對時去掉 query（Claude Code 會帶 ?beta=true）。"""
    return method == "POST" and urlsplit(path).path.rstrip("/") == "/v1/messages"


def strip_hop_by_hop(headers):
    """去掉 hop-by-hop 和 Connection 裡點名的 header。headers 是 (name, value) list。"""
    named = {
        tok.strip().lower()
        for name, value in headers if name.lower() == "connection"
        for tok in value.split(",")
    }
    drop = HOP_BY_HOP | named
    return [(n, v) for n, v in headers if n.lower() not in drop]


_log_lock = threading.Lock()


def write_log(entry):
    line = json.dumps(entry, ensure_ascii=False)
    with _log_lock:
        path = os.environ.get("PROXY_LOG")
        if path:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        else:
            print(line, file=sys.stderr, flush=True)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # 回應用 chunked 一段一段送，連線可以重用

    def log_message(self, fmt, *args):  # 預設會把 request line 印到 stderr；紀錄改走 write_log
        pass

    def _read_body(self):
        length = self.headers.get("Content-Length")
        if length is not None:
            return self.rfile.read(int(length))
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            return self._read_chunked()
        return b""

    def _read_chunked(self):
        parts = []
        while True:
            size = int(self.rfile.readline().split(b";")[0].strip(), 16)
            if size == 0:
                while self.rfile.readline() not in (b"\r\n", b"\n", b""):  # trailer
                    pass
                return b"".join(parts)
            parts.append(self.rfile.read(size))
            self.rfile.readline()  # chunk 後的 CRLF

    def _handle(self):
        body = self._read_body()
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "path": urlsplit(self.path).path,
            "model": None,
            "est_input": None,
            "max_tokens": None,
            "decision": "forwarded",
            "upstream_status": None,
        }
        try:
            if is_budgeted(self.command, self.path):
                parsed = parse_body(body)
                if parsed is None:  # 估不出來就不放行
                    entry["decision"] = "blocked_unparseable"
                    self._send_error(400, "budget proxy: cannot parse request body as a JSON object")
                    return
                limit = max_tokens_limit()
                est_input, max_tokens, est_total, allowed = check_budget(parsed, limit)
                model = parsed.get("model")
                entry.update(model=model if isinstance(model, str) else None,
                             est_input=est_input, max_tokens=max_tokens)
                if not allowed:
                    entry["decision"] = "blocked"
                    self._send_error(400, f"budget proxy: estimated {est_total} tokens > {limit}")
                    return
            entry["upstream_status"] = self._forward(body)
        finally:
            write_log(entry)

    def _send_error(self, status, message, error_type="invalid_request_error"):
        payload = json.dumps({"type": "error", "error": {"type": error_type, "message": message}}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _forward(self, body):
        headers = strip_hop_by_hop(
            [(n, v) for n, v in self.headers.items() if n.lower() not in ("host", "content-length")]
        )
        conn = http.client.HTTPSConnection(UPSTREAM_HOST, timeout=UPSTREAM_TIMEOUT_S)
        try:
            conn.putrequest(self.command, self.path, skip_accept_encoding=True)
            for n, v in headers:
                conn.putheader(n, v)
            if body or self.command in ("POST", "PUT", "PATCH"):
                conn.putheader("Content-Length", str(len(body)))
            try:
                conn.endheaders(body or None)
                resp = conn.getresponse()
            except OSError as e:  # 連不上上游：還沒送出任何回應，回 502
                self._send_error(502, f"budget proxy: upstream error: {e}", "api_error")
                return None

            self.send_response_only(resp.status, resp.reason)
            # http.client 已經解掉上游的 chunked；Content-Length 也不沿用，一律自己用 chunked 重送
            for n, v in strip_hop_by_hop(resp.getheaders()):
                if n.lower() != "content-length":
                    self.send_header(n, v)
            no_body = self.command == "HEAD" or resp.status in (204, 304) or 100 <= resp.status < 200
            if not no_body:
                self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            if not no_body:
                while True:
                    chunk = resp.read1(CHUNK)  # read1：有多少給多少，SSE 不會被攢成一大包
                    if not chunk:
                        break
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
                    self.wfile.flush()
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
            return resp.status
        finally:
            conn.close()

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _handle


def main():
    server = ThreadingHTTPServer((LISTEN_HOST, LISTEN_PORT), Handler)
    print(f"budget proxy：http://{LISTEN_HOST}:{LISTEN_PORT} → https://{UPSTREAM_HOST}，"
          f"上限 {max_tokens_limit()}，紀錄 {os.environ.get('PROXY_LOG') or 'stderr'}",
          file=sys.stderr, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
