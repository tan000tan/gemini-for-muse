# gemini-for-muse
[工具合集站](https://everything-for-muse.cloud.run) · [主页](https://jinchuntan.com) · 邮箱 me@jinchuntan.com


让 Muse 调用 Gemini 的两条路线：重要任务吃 Google AI Pro 订阅额度，日常分担走 Gemini API 免费层。

Muse 是 Meta 的个人 AI 助手（[muse.ai](https://muse.ai)）。本仓库是教程加脚本集，不是插件或 SDK：照着做，就能让 Muse 把审查、编码和日常分担任务派给 Gemini。本仓库非 Google 官方项目，与 Google、Meta 均无隶属关系。

Let Muse call Gemini two ways: Antigravity CLI (`agy`) on a Google AI Pro subscription for serious work, and the Gemini API free tier for routine offload. Keywords: Antigravity CLI, Google AI Pro, Gemini API free tier, `loadCodeAssist` timeout, `HTTPS_PROXY`.

## 两条路线怎么选

| | 路线一：agy（Antigravity CLI） | 路线二：Gemini API |
|---|---|---|
| 额度 | Google AI Pro 订阅的 Antigravity 额度 | API 免费层，与订阅无关 |
| 模型 | Neon、Carbon、Helium、Hydrogen、Orchestrator、Claude Opus/Sonnet 5.5（简称，以 `agy models` 实测为准） | Flash-Lite、Flash、Hydrogen、Helium（免费层，以官方 Models 页为准） |
| 适合 | 重要审查、编码、长文档、技术核查 | 摘要、分类、翻译、初筛 |
| 代价 | 按 agent 干的活扣额度，周上限是瓶颈 | 免费层限流，内容可能被用于改进产品 |
| 教程 | [docs/agy-tutorial.md](docs/agy-tutorial.md) | [docs/gemini-api-tutorial.md](docs/gemini-api-tutorial.md) |

## 快速开始

路线一，在 Muse 侧装官方 agy 并登录 Pro 账号（细节和前提见 [agy 教程](docs/agy-tutorial.md)）：

```bash
installer="$(mktemp)"
curl -fsSL https://antigravity.google/cli/install.sh -o "$installer"
less "$installer"          # 先看一遍脚本再执行
bash "$installer" && rm -f "$installer"
export PATH="$HOME/.local/bin:$PATH"   # agy 装在这里，不在 PATH 里会 command not found
agy login --no-browser
agy models                 # 从输出里复制完整的模型 ID
agy -p '只回复 OK' --model <model-id> --mode plan --sandbox --output-format json
```

如果 agy 部分请求不走代理、直连 Google 超时，用本仓库的网络转发包装器，见 [agy 教程的故障一节](docs/agy-tutorial.md#故障登录超时-loadcodeassist)。

路线二：先在 Google AI Studio 建 Key，在本地终端用仓库脚本验证连通性，再按 [Gemini API 教程](docs/gemini-api-tutorial.md) 经 Muse 安全录入注册成连接器，供 Muse 调用。终端验证时 Key 用无回显方式读入，不要拼在命令行上：

```bash
read -r -s -p "GEMINI_API_KEY: " GEMINI_API_KEY && export GEMINI_API_KEY && echo
python3 scripts/gemini_api.py --prompt '只回复 OK'
```

## 仓库结构

```text
README.md                     本文件
docs/agy-tutorial.md          路线一教程
docs/gemini-api-tutorial.md   路线二教程
scripts/gemini_api.py         Gemini API 通用调用脚本（Python 3，仅标准库）
scripts/agy-wrapper/          agy 网络转发包装器（代理出口环境用）
LICENSE                       MIT
```

## 安全边界

- 不抠 OAuth 令牌给别的软件，不多账号轮换，不把 agy 封装成通用模型 API 代理对外转发。
- API Key 只进安全存储，不发聊天、不进仓库、不写日志、不拼命令行。
- 私密内容不走 API 免费层；路线一是个人订阅账号，也不是企业级零留存环境，核心凭据和受合规约束的机密数据两条路线都不要发。
- API 项目不要关联结算账号，避免超额真扣钱。

## Muse 桥接系列

| 仓库 | 一句话 |
|---|---|
| [windows-for-muse](https://github.com/tan000tan/windows-for-muse) | 让 Muse 看图操控你的电脑 |
| [wechat-for-muse](https://github.com/tan000tan/wechat-for-muse) | 让 Muse 住进微信 |
| [amap-for-muse](https://github.com/tan000tan/amap-for-muse) | 让 Muse 会用高德地图 |
| [qq-for-muse](https://github.com/tan000tan/qq-for-muse) | 让 Muse 住进 QQ |
| [deepseek-for-muse](https://github.com/tan000tan/deepseek-for-muse) | 让 Muse 把长文本阅读与报告生成外包给 DeepSeek（非 agent） |
| [gemini-for-muse](https://github.com/tan000tan/gemini-for-muse) | 让 Muse 调用 Gemini 分担审查、编码与日常任务 |

## License

MIT，见 [LICENSE](LICENSE)。
