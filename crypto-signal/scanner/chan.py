"""
缠论核心计算：K 线包含关系处理 + 顶/底分型识别。

约定：传入的 K 线列表为「已剔除未收盘那一根」的纯收盘 K 线，最早→最新排序。
每根 K 线是 dict，至少包含 high / low / vol 字段。
"""


def merge_inclusion(klines: list[dict]) -> list[dict]:
    """
    K 线包含关系处理（缠论标准前置步骤）。

    相邻两根若一根完全包含另一根，则按当前走势方向合并：
    向上时取「高高、低高」，向下时取「低低、高低」。合并后成交量累加。
    返回处理后的 K 线列表，每根额外带 idx_start / idx_end 指向原始下标区间。
    """
    if not klines:
        return []

    merged = [
        {
            "high": klines[0]["high"],
            "low": klines[0]["low"],
            "vol": klines[0]["vol"],
            "close": klines[0]["close"],
            "idx_start": 0,
            "idx_end": 0,
        }
    ]
    direction = 1  # 1=向上, -1=向下；初值不影响首次非包含时的修正

    for i in range(1, len(klines)):
        k = klines[i]
        last = merged[-1]
        contained = (
            (last["high"] >= k["high"] and last["low"] <= k["low"])
            or (last["high"] <= k["high"] and last["low"] >= k["low"])
        )
        if contained:
            if direction > 0:  # 向上：高取高、低取高
                last["high"] = max(last["high"], k["high"])
                last["low"] = max(last["low"], k["low"])
            else:              # 向下：高取低、低取低
                last["high"] = min(last["high"], k["high"])
                last["low"] = min(last["low"], k["low"])
            last["vol"] += k["vol"]
            last["close"] = k["close"]
            last["idx_end"] = i
        else:
            # 用「新 K 线相对上一合并 K 线的高点」更新走势方向
            if k["high"] > last["high"]:
                direction = 1
            elif k["high"] < last["high"]:
                direction = -1
            merged.append(
                {
                    "high": k["high"],
                    "low": k["low"],
                    "vol": k["vol"],
                    "close": k["close"],
                    "idx_start": i,
                    "idx_end": i,
                }
            )
    return merged


def is_bottom_fractal(a: dict, b: dict, c: dict) -> bool:
    """底分型：中间 K 线的高、低点都同时低于左右两根。"""
    return (
        b["low"] < a["low"]
        and b["low"] < c["low"]
        and b["high"] < a["high"]
        and b["high"] < c["high"]
    )


def is_top_fractal(a: dict, b: dict, c: dict) -> bool:
    """顶分型：中间 K 线的高、低点都同时高于左右两根。"""
    return (
        b["high"] > a["high"]
        and b["high"] > c["high"]
        and b["low"] > a["low"]
        and b["low"] > c["low"]
    )


def volume_expanded(merged: list[dict], mid: int, window: int, factor: float) -> bool:
    """判断分型中枢 K 线（下标 mid）是否相对前 window 根明显放量。"""
    start = max(0, mid - window)
    prior = merged[start:mid]
    if not prior:
        return False
    avg = sum(m["vol"] for m in prior) / len(prior)
    return avg > 0 and merged[mid]["vol"] >= avg * factor


def recent_bottom_fractal(merged: list[dict], recent: int, window: int, factor: float):
    """
    在最近 `recent` 根（处理后的）K 线范围内，查找「刚被确认的底分型 + 放量」。

    分型的中枢 K 线是中间那根，其右侧 K 线收盘即视为确认。
    recent=1 表示只认「中枢=倒数第二根、由最新一根刚确认」的分型 —— 天然去重。
    命中返回 dict(mid=中枢下标, low=中枢最低价)，否则返回 None。
    """
    n = len(merged)
    if n < 3:
        return None
    # 中枢候选下标：从最新可确认的 (n-2) 往前推 recent 个
    hi = n - 2
    lo = max(1, n - 1 - recent)
    for mid in range(hi, lo - 1, -1):
        a, b, c = merged[mid - 1], merged[mid], merged[mid + 1]
        if is_bottom_fractal(a, b, c) and volume_expanded(merged, mid, window, factor):
            return {"mid": mid, "low": b["low"]}
    return None
