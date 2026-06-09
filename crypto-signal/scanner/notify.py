"""Telegram 推送。未配置 Token/ChatID 时退化为打印到日志（方便本地测试）。"""
import requests

from . import config


def _format(signals: list[dict]) -> str:
    """把命中信号整理成一条 Telegram 消息（HTML 格式）。"""
    lines = ["🟢 <b>买点提醒 · 多级别共振</b>", ""]
    for s in signals:
        sym = s["symbol"]
        base = sym[:-len(config.QUOTE_ASSET)] if sym.endswith(config.QUOTE_ASSET) else sym
        tv = f"https://www.tradingview.com/chart/?symbol=BINANCE:{sym}.P"
        lines.append(
            f"<b>{base}</b> / {config.QUOTE_ASSET}　现价 <code>{s['price']:g}</code>\n"
            f"　30m 跌幅 {s['decline_pct']*100:.1f}%（{s['m30_high']:g}→{s['m30_low']:g}）\n"
            f"　5m底分型✅　1m底分型✅\n"
            f"　<a href=\"{tv}\">TradingView</a>"
        )
        lines.append("")
    lines.append("⚠️ 仅为技术信号提示，非投资建议，注意风险与止损。")
    return "\n".join(lines)


def send(signals: list[dict]) -> None:
    """推送命中信号；无命中则不发。"""
    if not signals:
        return
    text = _format(signals)

    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        print("[notify] 未配置 Telegram，信号如下：\n" + text)
        return

    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        r = requests.post(
            url,
            json={
                "chat_id": config.TELEGRAM_CHAT_ID,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=config.REQUEST_TIMEOUT,
        )
        if r.status_code != 200:
            print(f"[notify] Telegram 发送失败 HTTP {r.status_code}: {r.text[:200]}")
        else:
            print(f"[notify] 已推送 {len(signals)} 个买点")
    except requests.RequestException as e:
        print(f"[notify] Telegram 发送异常: {e}")
