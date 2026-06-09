"""
币安 U 本位合约（USDT-M Futures）公开行情接口封装。

只用到「公开行情数据」，不需要 API Key，不涉及下单/资金，纯只读，安全。
内置对限频（429/418）和服务端错误（5xx）的退避重试。
"""
import time
import requests

from . import config


class BinanceError(Exception):
    pass


_session = requests.Session()
_session.headers.update({"User-Agent": "crypto-signal-scanner/1.0"})


def _get(path: str, params: dict | None = None, max_retries: int = 4):
    """带退避重试的 GET 请求。"""
    url = config.FAPI_BASE.rstrip("/") + path
    delay = 1.0
    last_err = None
    for _ in range(max_retries):
        try:
            r = _session.get(url, params=params, timeout=config.REQUEST_TIMEOUT)
            if r.status_code == 200:
                return r.json()
            # 451 = 地域封锁；403 可能是出网策略拦截
            if r.status_code in (403, 451):
                raise BinanceError(
                    f"接口返回 {r.status_code}（疑似地域封锁/出网拦截）：{url}。"
                    f"请考虑设置 BINANCE_FAPI_BASE 反向代理或 HTTPS_PROXY 代理。"
                )
            # 429/418 限频，或 5xx，退避重试
            if r.status_code in (418, 429) or r.status_code >= 500:
                last_err = BinanceError(f"HTTP {r.status_code}: {r.text[:150]}")
                time.sleep(delay)
                delay *= 2
                continue
            raise BinanceError(f"HTTP {r.status_code}: {r.text[:200]}")
        except requests.RequestException as e:
            last_err = e
            time.sleep(delay)
            delay *= 2
    raise BinanceError(f"请求多次失败：{url} :: {last_err}")


def list_usdt_perpetual_symbols() -> list[str]:
    """获取全部正在交易中的 U 本位永续合约交易对（如 BTCUSDT）。"""
    data = _get("/fapi/v1/exchangeInfo")
    symbols = []
    for s in data.get("symbols", []):
        if (
            s.get("status") == "TRADING"
            and s.get("contractType") == "PERPETUAL"
            and s.get("quoteAsset") == config.QUOTE_ASSET
        ):
            symbols.append(s["symbol"])
    return symbols


def get_klines(symbol: str, interval: str, limit: int) -> list[dict]:
    """
    拉取某交易对某周期的 K 线。

    返回最早→最新排序的列表，每根包含 high/low/close/volume 等字段。
    注意：币安返回的最后一根是「正在形成、尚未收盘」的 K 线，调用方需自行剔除。
    """
    raw = _get(
        "/fapi/v1/klines",
        {"symbol": symbol, "interval": interval, "limit": limit},
    )
    out = []
    for k in raw:
        out.append(
            {
                "open_time": k[0],
                "open": float(k[1]),
                "high": float(k[2]),
                "low": float(k[3]),
                "close": float(k[4]),
                "vol": float(k[5]),
                "close_time": k[6],
            }
        )
    return out
