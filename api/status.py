"""
Vercel Python Serverless 函数：轻量健康检查。

不做完整扫描，仅返回当前可扫合约数量、运行区域、关键策略参数与
Telegram 配置状态，供前端 dashboard 快速展示系统就绪情况。

请求：GET /api/status
响应：JSON
  {"ok": true, "symbols_count": N, "region": "...", "config": {...},
   "telegram_configured": true/false}
  拉取合约列表失败（如地域封锁）时返回 {"ok": false, "error": "..."}，HTTP 仍为 200。
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "crypto-signal"))

import json
from http.server import BaseHTTPRequestHandler

from scanner import binance, config


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        def _write(payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        try:
            symbols = binance.list_usdt_perpetual_symbols()
        except Exception as e:  # noqa: BLE001 拉取失败返回 ok:false，HTTP 200
            _write({"ok": False, "error": f"{type(e).__name__}: {e}"})
            return

        _write({
            "ok": True,
            "symbols_count": len(symbols),
            "region": os.environ.get("VERCEL_REGION", ""),
            "config": {
                "m30_decline_min": config.M30_DECLINE_MIN,
                "m30_lookback": config.M30_LOOKBACK,
                "vol_factor": config.VOL_FACTOR,
                "require_m5": config.REQUIRE_M5,
                "require_m1": config.REQUIRE_M1,
            },
            "telegram_configured": bool(
                config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID
            ),
        })
