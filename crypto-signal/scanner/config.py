"""
策略与运行参数集中配置。

所有阈值都可以通过环境变量覆盖（方便在 GitHub Actions 里不改代码就调参），
不设环境变量时使用这里的默认值。初期建议先用默认值跑，观察一段时间再微调。
"""
import os


def _f(name: str, default: float) -> float:
    """读取浮点型环境变量。"""
    v = os.environ.get(name)
    return float(v) if v not in (None, "") else default


def _i(name: str, default: int) -> int:
    """读取整型环境变量。"""
    v = os.environ.get(name)
    return int(v) if v not in (None, "") else default


def _b(name: str, default: bool) -> bool:
    """读取布尔型环境变量（1/true/yes 视为 True）。"""
    v = os.environ.get(name)
    if v in (None, ""):
        return default
    return v.strip().lower() in ("1", "true", "yes", "y", "on")


# ── 网络 / 接口 ────────────────────────────────────────────────────────────
# 币安 U 本位合约接口。若被地域封锁（451），可改用反向代理地址，或设置 HTTPS_PROXY。
FAPI_BASE = os.environ.get("BINANCE_FAPI_BASE", "https://fapi.binance.com")
REQUEST_TIMEOUT = _i("REQUEST_TIMEOUT", 15)
MAX_WORKERS = _i("MAX_WORKERS", 12)          # 并发请求线程数（别太高，避免触发限频）
QUOTE_ASSET = os.environ.get("QUOTE_ASSET", "USDT")   # 只扫 U 本位（USDT）永续

# ── 30 分钟级别：前置"较长距离下跌"判断 ──────────────────────────────────────
M30_LOOKBACK = _i("M30_LOOKBACK", 10)        # 回看多少根 30m K 线（10 根≈5 小时）
M30_DECLINE_MIN = _f("M30_DECLINE_MIN", 0.04)  # 这段区间内最高→最低跌幅至少 4%
M30_NEAR_BOTTOM = _f("M30_NEAR_BOTTOM", 0.02)  # 当前价仍在区间低点附近（≤低点*1.02），即还没大幅反弹

# ── 分型 / 成交量 ──────────────────────────────────────────────────────────
VOL_WINDOW = _i("VOL_WINDOW", 5)             # 计算量能均值用的前 N 根（处理后的）K 线
VOL_FACTOR = _f("VOL_FACTOR", 1.5)           # 分型中枢 K 线量能需 ≥ 均值 * 该倍数 才算"放量"

# 5 分钟底分型：只认"最新一根已收盘 K 线刚确认"的分型（=最近一次），天然去重，避免重复提醒
M5_RECENT = _i("M5_RECENT", 1)
REQUIRE_M5 = _b("REQUIRE_M5", True)          # 是否强制要求 5m 底分型（你说"最好也有"，默认 True，可关）

# 1 分钟底分型：允许是最近几根内确认的（捕捉 5m 边界附近的 1m 底）
M1_RECENT = _i("M1_RECENT", 3)
REQUIRE_M1 = _b("REQUIRE_M1", True)

# ── K 线拉取根数 ───────────────────────────────────────────────────────────
LIMIT_30M = _i("LIMIT_30M", 40)
LIMIT_5M = _i("LIMIT_5M", 80)
LIMIT_1M = _i("LIMIT_1M", 90)

# ── Telegram ──────────────────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
