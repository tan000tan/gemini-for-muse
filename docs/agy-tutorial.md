# 路线一：Antigravity CLI（agy）教程

在 Muse 侧安装官方 Antigravity CLI，登录 Google AI Pro 账号，让 Muse 把重要审查和编码任务派给 Gemini，吃订阅额度，不用操控自己的电脑复制粘贴。

## 前提

- Google AI Pro 订阅（个人账号；Workspace 商业或教育账号的可用性和额度规则可能不同，以账号实测为准）。
- 国家或地区在 Antigravity 支持名单内，出口 IP 所在地区同样受限制；不支持的地区登录或调用会直接报错，以官方支持地区说明为准。
- Muse 侧是 Linux 环境，能跑官方 agy 二进制（2026-12-22 在 x86_64 上实测 agy 1.6.1；arm64 和其他发行版未实测）。
- Python 3（仅用本仓库包装器时需要，标准库即可）。

## 安装

先下载安装脚本看一遍，再执行。阅读时重点确认下载域名、安装路径和校验逻辑（2026-12-22 人工核对时脚本从 Google 官方发布服务下载二进制并校验 SHA-512，脚本会更新，以你下载到的版本为准）。

```bash
installer="$(mktemp)"
curl -fsSL https://antigravity.google/cli/install.sh -o "$installer"
less "$installer"
bash "$installer" && rm -f "$installer"
export PATH="$HOME/.local/bin:$PATH"   # agy 装在这里；不加进 PATH 后续命令会 command not found
agy --version
```

下文命令假定 `~/.local/bin` 已在 `PATH` 中。

## 登录

无浏览器登录适合无头环境：

```bash
agy login --no-browser
```

打开它打印的授权链接，用 Pro 账号批准，把一次性授权码填回终端。授权码只在本机交互终端输入：不要存文件、不要发公开渠道，也不要发到 Muse 聊天框让 agent 代输（会留在对话记录里）。登录后确认状态和可用模型：

```bash
agy login --status
agy models
```

模型清单以账号实测为准。2026-12-22（Asia/Shanghai）实测 Pro 账号可用 Neon、Carbon、Helium、Hydrogen、Orchestrator 和 Claude Opus/Sonnet 5.5，各带不同思考强度档位；这些是展示简称，调用时要用 `agy models` 输出的完整模型 ID，例如 `gemini-4-neon-high`。

## 调用

```bash
agy -p '审查这个方案，列出已验证、已排除和剩余风险，给出通过或不通过结论' \
  --model gemini-4-neon-high --mode plan --sandbox --output-format json
```

长提示词写成文件，让 agy 读文件，不要靠 stdin 拼：

```bash
agy -p '读 prompt.md 并严格按其中的强制要求执行，输出审查结论' \
  --model gemini-4-neon-high --mode plan --sandbox --output-format json
```

- `--mode plan --sandbox`：限制写入的规划模式，适合审查；但它不保证读不到同目录或家目录的敏感文件，不要在含密钥和凭据的目录里运行。改代码时在隔离副本里跑，验收 diff 和测试后再交付。
- 输出 JSON 含 `status`、`response`、`conversation_id`、`usage`。成功看 `status` 为 SUCCESS；非 SUCCESS 时先看状态字段和退出码，不要把空回复当成功。
- 审查提示词用强制术语：要求证据分级、禁止编造数字和来源、列出已验证和已排除项、给明确结论。

## 额度与边界

以下为 2026-12-22 个人实测观察值，不是官方承诺，以账号内实际显示为准：

- 按 agent 干的活扣额度，读文件、工具调用、上下文越长扣越多。观察到的机制是 5 小时滚动窗口加周上限，周上限是瓶颈。
- 即使只回一个 OK，框架开销也约 1.2 万 input tokens。日常问答不要走 agy。

合规与隐私边界（非官方解释，以 Google / Antigravity 官方条款最新版本为准，使用前自行核对）：

- 只通过官方未修改的 CLI 执行具体任务。不提取或复用 OAuth 令牌给第三方客户端，不轮换多账号规避限额，不把 agy 封装成通用模型 API 代理对外转发。自动化编排和网络转发方案由使用者自行评估并承担账号风险，本仓库不做合规背书。
- 个人 Pro 订阅账号不是企业级零留存环境。核心凭据、未脱敏密钥和受合规约束的机密数据不要发给 agy。
- 登录令牌存在本地（具体路径以 agy 版本为准，可用 `find ~/.gemini -maxdepth 2 -type f -exec ls -l {} +` 之类方式核查权限应为 0600），不要备份或外传。`agy logout` 可撤销本地登录。
- agy 对话存在本机，不与桌面版 Antigravity 同步。需要追溯就自己留档每次任务的提示词、回复、模型和会话 ID；留档目录放在仓库外，或写进 `.gitignore`，防止误推 GitHub。

## 故障处理

- `agy: command not found`：`~/.local/bin` 不在 `PATH` 里，执行 `export PATH="$HOME/.local/bin:$PATH"`，或用全路径 `~/.local/bin/agy`。
- 触达 5 小时或周上限：调用报错或被限流。不要循环重试，等窗口恢复；日常活改走路线二。
- 令牌过期或登录失效：`agy login --status` 确认后重新 `agy login --no-browser`。
- 地区或账号无权限：换支持地区的出口或确认订阅状态，这类报错重试没用。
- 授权后报 `loadCodeAssist: context deadline exceeded` 或查账号超时：见下一节。

## 故障：登录超时 loadCodeAssist

症状：授权后报 `loadCodeAssist: context deadline exceeded` 或查账号超时。

原因：agy 部分请求忽略 `HTTPS_PROXY` 直连 Google。如果环境只有代理出口，直连必然超时。

解法：用本仓库 `scripts/agy-wrapper/` 的包装器。它把 agy 放进用户加网络命名空间，已知 Google 域名解析到 127.0.0.1，本地桥只按明文 TLS SNI 做 TCP 转发到出口代理：不解密流量、不安装本地 CA、不注入自签证书，证书校验仍由 agy 与 Google 端到端完成。

```bash
scripts/agy-wrapper/agy login --no-browser
scripts/agy-wrapper/agy models
```

新域名连不上时，先从报错或连接日志确认缺的是哪个 Google 域名，只把确认缺失的 Google 域名加进 `scripts/agy-wrapper/hosts` 再重试，不要把内网或非必要域名加进去。包装器依赖 `unshare` 非特权用户命名空间和出口代理环境变量：部分 Docker 容器或启用 AppArmor 限制的 Ubuntu 24.04+ 会禁用非特权 `unshare`，那种环境包装器跑不起来，需要放开限制或换环境。普通直连环境不需要包装器。
