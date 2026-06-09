"""
Vercel Python Serverless 函数：执行缠论多级别共振选币扫描。

复用 crypto-signal/scanner 包的现有逻辑：拉取全部 U 本位永续合约，
多线程并发逐级（30m→5m→1m）判断买点，命中后推送 Telegram。
供 Vercel Cron 定时触发，也可被前端 dashboard 手动调用。

请求：GET /api/scan
  鉴权（设置了 CRON_SECRET 时必须）：
    - 请求头 Authorization: Bearer <CRON_SECRET>（Vercel Cron 自动携带）
    - 或 URL query 参数 ?key=<CRON_SECRET>
  可选 query 参数：
    - limit=N  只扫前 N 个合约（默认不限制，用于规避 serverless 超时）
    - dry=1    只返回信号、不推送 Telegram
响应：JSON
  {"ok": true, "scanned": N, "hits": [...], "errors": M, "duration_sec": x.x, "ts": ...}
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "crypto-signal"))

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

from scanner import strategy, binance, notify, config


def _check_auth(headers, query):
    """鉴权：设置了 CRON_SECRET 时校验，未设置则放行（开发模式）。"""
    secret = os.environ.get("CRON_SECRET", "")
    if not secret:
        return True
    auth = headers.get("Authorization", "") or headers.get("authorization", "")
    if auth == f"Bearer {secret}":
        return True
    key = (query.get("key", [""]) or [""])[0]
    if key == secret:
        return True
    return False


def _run_scan(limit, dry):
    """执行扫描，返回结果 dict。"""
    t0 = time.time()
    symbols = binance.list_usdt_perpetual_symbols()
    if limit is not None and limit > 0:
        symbols = symbols[:limit]

    signals = []
    errors = 0
    with ThreadPoolExecutor(max_workers=config.MAX_WORKERS) as ex:
        futures = {ex.submit(strategy.evaluate, s): s for s in symbols}
        for fut in as_completed(futures):
            try:
                res = fut.result()
                if res:
                    signals.append(res)
            except Exception:  # noqa: BLE001 单个币失败不影响整体
                errors += 1

    signals.sort(key=lambda s: s["decline_pct"], reverse=True)

    if not dry:
        try:
            notify.send(signals)
        except Exception:  # noqa: BLE001 推送失败不影响扫描结果返回
            pass

    return {
        "ok": True,
        "scanned": len(symbols),
        "hits": signals,
        "errors": errors,
        "duration_sec": round(time.time() - t0, 1),
        "ts": int(time.time()),
    }


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)

        def _write(status, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        if not _check_auth(self.headers, query):
            _write(401, {"ok": False, "error": "unauthorized"})
            return

        # 解析可选参数
        limit = None
        raw_limit = (query.get("limit", [""]) or [""])[0]
        if raw_limit:
            try:
                limit = int(raw_limit)
            except ValueError:
                limit = None
        dry = (query.get("dry", [""]) or [""])[0] in ("1", "true", "yes")

        try:
            result = _run_scan(limit, dry)
            _write(200, result)
        except Exception as e:  # noqa: BLE001 整体失败也返回 200 便于前端展示
            _write(200, {"ok": False, "error": f"{type(e).__name__}: {e}"})
