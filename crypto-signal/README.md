# 币安 U 本位合约 · 缠论分型多级别共振选币系统

通过 **GitHub Actions 定时 Workflow** 每 5 分钟自动扫描币安**全部 U 本位永续合约**，
当某个币同时满足「多级别共振买点」时，推送 **Telegram** 提醒你。

> ⚠️ 本系统只读取币安**公开行情数据**，不需要 API Key，**不下单、不碰你的资金**。
> 所有信号仅为技术参考，**不构成投资建议**，请自行判断并控制风险。

---

## 策略逻辑（做多 / 找买点）

按级别由大到小三步判断，前一步通过才看下一级别（既符合逻辑层次，又能减少接口请求）：

| 级别 | 条件 |
|------|------|
| **30 分钟** | 最近一段（默认 10 根≈5 小时）走出**较长距离下跌**（最高→最低跌幅 ≥ 4%），且当前价仍在低点附近（还没大幅反弹） |
| **5 分钟** | 出现**底分型 + 放量**（取最新一根刚确认的分型，天然去重） |
| **1 分钟** | 最近几根内出现**底分型 + 放量** |

三者全部满足 → 触发买点信号。

实现细节：
- 分型识别前会先做缠论标准的 **K 线包含关系处理**（`chan.py`）。
- 底分型 = 中间 K 线的高点、低点都同时低于左右相邻 K 线。
- 放量 = 分型中枢 K 线成交量 ≥ 前 5 根均量 × 1.5。

---

## 三步开通

### 1. 创建 Telegram 机器人，拿到 Token 和 Chat ID
1. 在 Telegram 里搜索 **@BotFather**，发送 `/newbot`，按提示起名，拿到 **Bot Token**（形如 `123456:ABC-DEF...`）。
2. 给你新建的机器人**发一条任意消息**（必须先发，否则机器人无法主动私聊你）。
3. 浏览器打开 `https://api.telegram.org/bot<你的Token>/getUpdates`，在返回里找到 `"chat":{"id": 数字}`，这个数字就是 **Chat ID**。

### 2. 在 GitHub 仓库配置 Secrets
仓库 → **Settings → Secrets and variables → Actions → New repository secret**，添加两个：

| 名称 | 值 |
|------|----|
| `TELEGRAM_BOT_TOKEN` | 上一步的 Bot Token |
| `TELEGRAM_CHAT_ID` | 上一步的 Chat ID |

### 3. 启用并测试 Workflow
- 仓库 → **Actions** 标签页，若提示启用 workflows 则点击启用。
- 找到 **「币安买点扫描」**，点 **Run workflow** 手动触发一次，进日志看：
  - 出现 `[scan] 共 N 个 U 本位永续合约` → 接口连通正常 ✅
  - 若报 `403/451`（地域封锁）→ 见下方「常见问题」。

之后它会**每 5 分钟自动运行**，命中买点就给你发 Telegram。

---

## 调参（可选）

不改代码，在仓库 **Variables**（Settings → Secrets and variables → Actions → Variables）里
新增变量即可覆盖默认阈值，常用的：

| 变量 | 默认 | 含义 |
|------|------|------|
| `M30_DECLINE_MIN` | `0.04` | 30m 要求的最小跌幅（调大=更严格） |
| `M30_LOOKBACK` | `10` | 30m 回看根数 |
| `VOL_FACTOR` | `1.5` | 放量倍数（调大=要求更猛的量） |
| `REQUIRE_M5` | `true` | 是否强制要求 5m 底分型 |
| `REQUIRE_M1` | `true` | 是否强制要求 1m 底分型 |
| `M1_RECENT` | `3` | 1m 底分型允许的"最近几根"窗口 |

完整参数见 `scanner/config.py`。

---

## 本地测试

```bash
cd crypto-signal
pip install -r requirements.txt
python -m scanner.main          # 不配密钥时，命中信号直接打印到终端
```

---

## 常见问题

**Q：日志报 403 / 451，拉不到数据？**
币安对部分地区 IP（含 GitHub 美国跑机）有封锁。三种解决方式：
1. 在仓库 Variables 设 `BINANCE_FAPI_BASE` 为一个你自建的反向代理地址；
2. 在 Secrets 设 `HTTPS_PROXY` 为可用代理；
3. 改用[自托管 Runner](https://docs.github.com/actions/hosting-your-own-runners)（部署在不被封的服务器上）。

**Q：定时不准点 / 偶尔跳过？**
GitHub 定时任务在高峰期可能延迟数分钟甚至跳过，这是平台限制。对时效要求极高时，建议迁到自己的 VPS 跑 `cron`。

**Q：会重复提醒同一个币吗？**
5m 底分型只认「最新一根刚确认」的，每根 5m K 线对应一次，基本天然去重。

---

## 目录结构

```
crypto-signal/
├── scanner/
│   ├── config.py      # 所有阈值/参数（支持环境变量覆盖）
│   ├── binance.py     # 币安合约公开行情接口（含限频重试）
│   ├── chan.py        # 缠论：包含处理 + 顶/底分型
│   ├── strategy.py    # 30m→5m→1m 三级共振买点判断
│   ├── notify.py      # Telegram 推送
│   └── main.py        # 入口：并发扫描全市场
└── requirements.txt
.github/workflows/crypto-signal.yml   # 每 5 分钟定时触发
```
