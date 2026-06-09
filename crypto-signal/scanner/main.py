"""
入口：拉取全部 U 本位永续合约，多线程并发逐级判断买点，命中则推送 Telegram。

本地测试： python -m scanner.main
（不配 Telegram 密钥时，命中信号会直接打印到控制台。）
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import binance, config, notify, strategy


def main() -> int:
    t0 = time.time()
    try:
        symbols = binance.list_usdt_perpetual_symbols()
    except binance.BinanceError as e:
        print(f"[fatal] 获取合约列表失败：{e}")
        return 1

    print(f"[scan] 共 {len(symbols)} 个 U 本位永续合约，开始扫描…")

    signals = []
    errors = 0
    with ThreadPoolExecutor(max_workers=config.MAX_WORKERS) as ex:
        futures = {ex.submit(strategy.evaluate, s): s for s in symbols}
        for fut in as_completed(futures):
            sym = futures[fut]
            try:
                res = fut.result()
                if res:
                    signals.append(res)
                    print(f"[hit] {sym} 命中买点：{res['decline_pct']*100:.1f}% 跌幅")
            except binance.BinanceError as e:
                errors += 1
                if errors <= 3:  # 只打印前几条，避免刷屏
                    print(f"[warn] {sym}: {e}")
            except Exception as e:  # noqa: BLE001 单个币失败不影响整体
                errors += 1
                if errors <= 3:
                    print(f"[warn] {sym}: {type(e).__name__}: {e}")

    signals.sort(key=lambda s: s["decline_pct"], reverse=True)
    notify.send(signals)

    dt = time.time() - t0
    print(f"[done] 命中 {len(signals)} 个，出错 {errors} 个，耗时 {dt:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
