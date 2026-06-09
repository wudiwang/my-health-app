"""
多级别共振买点策略（做多视角）。

按级别从大到小、由粗到细分三步判断，前一步通过才拉下一级别数据，
既符合「30m 背景 → 5m → 1m」的逻辑层次，又能大幅减少 API 请求量：

  1. 30m：最近一段出现「较长距离下跌」，且当前价仍在低点附近（还没大幅反弹）。
  2. 5m ：出现「底分型 + 放量」（最新一根刚确认）。
  3. 1m ：最近几根内出现「底分型 + 放量」。

三步全部满足 → 触发买点信号。
"""
from . import binance, chan, config


def check_30m_decline(symbol: str):
    """第 1 步：30 分钟级别是否已走出一段较长下跌、且当前仍在底部附近。"""
    kl = binance.get_klines(symbol, "30m", config.LIMIT_30M)
    closed = kl[:-1]  # 剔除未收盘的最后一根
    if len(closed) < config.M30_LOOKBACK + 2:
        return None

    window = closed[-config.M30_LOOKBACK:]
    highs = [c["high"] for c in window]
    lows = [c["low"] for c in window]
    hi = max(highs)
    hi_idx = highs.index(hi)
    lo = min(lows)
    lo_idx = len(lows) - 1 - lows[::-1].index(lo)  # 最低点的最后一次出现位置

    if hi <= 0:
        return None
    decline = (hi - lo) / hi
    last_close = closed[-1]["close"]
    near_bottom = last_close <= lo * (1 + config.M30_NEAR_BOTTOM)

    # 低点出现在高点之后（确实是下跌）+ 跌幅达标 + 当前仍在底部附近
    if lo_idx > hi_idx and decline >= config.M30_DECLINE_MIN and near_bottom:
        return {"decline": decline, "hi": hi, "lo": lo, "last": last_close}
    return None


def check_tf_bottom(symbol: str, interval: str, limit: int, recent: int):
    """第 2/3 步通用：某周期最近是否出现「底分型 + 放量」。"""
    kl = binance.get_klines(symbol, interval, limit)
    closed = kl[:-1]
    merged = chan.merge_inclusion(closed)
    return chan.recent_bottom_fractal(merged, recent, config.VOL_WINDOW, config.VOL_FACTOR)


def evaluate(symbol: str):
    """
    对单个交易对完整判断买点。命中返回信号 dict，否则返回 None。
    任一级别数据不足/不满足即提前结束。
    """
    ctx30 = check_30m_decline(symbol)
    if not ctx30:
        return None

    if config.REQUIRE_M5:
        f5 = check_tf_bottom(symbol, "5m", config.LIMIT_5M, config.M5_RECENT)
        if not f5:
            return None
    else:
        f5 = check_tf_bottom(symbol, "5m", config.LIMIT_5M, config.M5_RECENT)

    if config.REQUIRE_M1:
        f1 = check_tf_bottom(symbol, "1m", config.LIMIT_1M, config.M1_RECENT)
        if not f1:
            return None
    else:
        f1 = check_tf_bottom(symbol, "1m", config.LIMIT_1M, config.M1_RECENT)

    return {
        "symbol": symbol,
        "price": ctx30["last"],
        "decline_pct": ctx30["decline"],
        "m30_high": ctx30["hi"],
        "m30_low": ctx30["lo"],
        "m5_hit": f5 is not None,
        "m1_hit": f1 is not None,
    }
