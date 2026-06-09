# 在 Vercel 上部署缠论选币系统

本文档说明如何把本仓库（币安 U 本位合约缠论多级别共振选币系统）部署到 **Vercel**，
以 Serverless Function + Cron 定时触发的方式 7×24 运行扫描，并通过 Telegram 推送命中信号。

---

## 一、架构概述

```
        每 5 分钟触发
Vercel Cron ──────────────► GET /api/scan  (Vercel Python Serverless Function)
                                  │
                                  ├─ 复用 crypto-signal/scanner 包
                                  ├─ 拉取全部 USDT 永续合约
                                  ├─ 多级别（30m → 5m → 1m）逐级判断买点
                                  └─ 命中 → 推送 Telegram

另有 GET /api/status —— 健康检查端点，返回可交易合约数量等信息。
```

- **运行区域固定为新加坡 `sin1`。** 这是关键配置（写在根目录 `vercel.json` 的
  `"regions": ["sin1"]`）。原因：Vercel 默认区域是 `iad1`（美国华盛顿），而**币安对美国 IP
  做地域封锁，会返回 HTTP 451**，导致接口完全不可用。选用新加坡区域可以绕开该封锁。
- `vercel.json` 是**纯 JSON，不能写注释**，所有说明性内容都集中在本文档里。

### vercel.json 关键配置

| 配置项 | 值 | 作用 |
| --- | --- | --- |
| `regions` | `["sin1"]` | 函数运行在新加坡，绕开币安对美国 IP 的 451 地域封锁 |
| `crons[].path` | `/api/scan` | 定时触发的扫描端点 |
| `crons[].schedule` | `*/5 * * * *` | 每 5 分钟执行一次（**注意 Hobby 套餐限制，见下文**） |
| `functions["api/scan.py"].maxDuration` | `60` | 函数最长执行 60 秒（Hobby 默认上限 10s，Pro 才支持到 60s+） |
| `functions["api/scan.py"].includeFiles` | `crypto-signal/scanner/**` | 把扫描包一并打包进函数，否则运行时找不到 `scanner` 模块 |
| `functions["api/status.py"].includeFiles` | `crypto-signal/scanner/**` | status 端点同样需要扫描包 |

---

## 二、部署步骤

1. **把仓库推到 GitHub**（已完成）。

2. **导入到 Vercel**：
   - 打开 [vercel.com](https://vercel.com)，用 GitHub 账号登录。
   - 点击 **New Project** → 找到并 **Import** 本仓库。
   - 直接点 **Deploy**（无需改构建设置，Vercel 会自动识别 `api/*.py` 为 Python 函数，
     并读取根目录的 `vercel.json`）。

3. **配置环境变量**：进入 Vercel 项目 **Settings → Environment Variables**，添加：

   | 变量名 | 必填 | 说明 |
   | --- | --- | --- |
   | `TELEGRAM_BOT_TOKEN` | 是 | Telegram 机器人 token（找 @BotFather 创建） |
   | `TELEGRAM_CHAT_ID` | 是 | 接收推送的 chat id（个人或群组） |
   | `CRON_SECRET` | 强烈建议 | 自己生成的随机字符串，用于保护 `/api/scan` 不被滥用。**Vercel Cron 触发时会自动带上 `Authorization: Bearer <CRON_SECRET>` 请求头鉴权**；外部触发时则用 `?key=<CRON_SECRET>` |
   | `BINANCE_FAPI_BASE` | 可选 | 自定义币安合约接口地址（默认 `https://fapi.binance.com`），需要走反代时再设 |
   | `HTTPS_PROXY` | 可选 | 若区域仍被封锁，可配置代理 |

   > 生成 `CRON_SECRET` 的一个简单方法：`openssl rand -hex 32`

4. **重新部署**使环境变量生效（Deployments → 最新一次 → ⋯ → Redeploy；或推一个新 commit）。
   环境变量是在构建/运行时注入的，新增后必须重新部署才会生效。

---

## 三、⚠️ 重要：Vercel Cron 频率限制

**Vercel 免费 Hobby 套餐的 Cron 每天只触发 1 次**，根本无法满足"每 5 分钟"的需求
（`vercel.json` 里写了 `*/5 * * * *`，但 Hobby 下会被降频到每天 1 次）。
两个方案二选一：

### 方案 A（推荐，省钱）：保持 Hobby + 外部免费定时服务

保持免费 Hobby 套餐，**不依赖 Vercel Cron**，改用外部免费定时服务每 5 分钟来 GET 一次扫描端点。
常用服务：[cron-job.org](https://cron-job.org)、[UptimeRobot](https://uptimerobot.com)。

**cron-job.org 配置要点：**
- 注册登录后 → **Create cronjob**。
- **URL** 填：`https://<你的域名>.vercel.app/api/scan?key=<CRON_SECRET>`
  （用 query 参数 `key` 传鉴权；或在 Advanced → Headers 里加
  `Authorization: Bearer <CRON_SECRET>` 也可）。
- **Schedule / 间隔**：选 **Every 5 minutes**（即每 5 分钟一次）。
- 保存即可。它会按 GET 周期性命中 `/api/scan`，效果等同 Cron。

> 注意：既然此时真正的触发来自外部，`vercel.json` 里的 `crons` 在 Hobby 下不会真正按 5 分钟跑，
> 留着也无妨（升级 Pro 后即自动生效）。

### 方案 B：升级 Vercel Pro（$20/月）

升级到 **Vercel Pro** 后，`vercel.json` 里的 `*/5 * * * *` **直接生效**，
获得分钟级 Cron，无需任何外部服务，函数 `maxDuration` 也能用到 60 秒。

---

## 四、验证部署

部署完成后访问健康检查端点：

```
https://<你的域名>.vercel.app/api/status
```

- **正常**：返回 JSON，含 `symbols_count`（可交易 USDT 永续合约数量，应为**数百个**）。
  这说明新加坡区域能正常访问币安接口。
- **异常**：若返回的 JSON 里 `error` 含 **451 / 地域封锁 / restricted location** 等字样，
  说明当前区域仍被封。改 `vercel.json` 的 `regions`，换成其它非美国区域再重部署：
  - `hnd1`（东京）
  - `fra1`（法兰克福）

---

## 五、手动测试扫描

```
https://<你的域名>.vercel.app/api/scan?key=<CRON_SECRET>&dry=1
```

- `key=<CRON_SECRET>`：鉴权（若设置了 `CRON_SECRET`，必带）。
- `dry=1`：**只跑扫描、返回信号 JSON，但不推送 Telegram**，方便手动验证逻辑是否正常。
- 去掉 `dry=1` 则会真实推送命中信号到 Telegram。

---

## 六、成本 / 时效说明

- **冷启动**：Serverless 函数空闲后会冷启动，首次请求略慢，属正常现象。
- **函数超时**：
  - Hobby 套餐函数超时 **10 秒**；
  - Pro 套餐可配置到 **60 秒**（即 `vercel.json` 中的 `maxDuration: 60`）。
- **全市场超时风险**：当前全市场有 **300+ 个合约**，多线程逐级扫描可能在 10 秒内跑不完。
  应对方式：
  - 给 `/api/scan` 加 `?limit=N` 参数**分批扫描**（例如分几个外部定时任务，各扫一段），
    避免单次超时；
  - 或直接**升级 Pro** 拿到 60 秒额度，一次扫完整个市场。
