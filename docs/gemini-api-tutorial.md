# 路线二：Gemini API 连接器教程

用 Google AI Studio 的 API Key 接 Gemini API 免费层，干摘要、分类、翻译、初筛这类日常活，分担 Muse 的额度。API 与 Google AI Pro 订阅是两套账，不吃订阅额度。

## 前提

- Google AI Studio 能建 API Key。部分地区不在支持名单（以官方支持地区列表为准），调用时的出口 IP 所在地同样受限制：建 Key 成功但出口 IP 在受限地区，调用仍会失败。能不能用以实际创建和首次调用成功为准。
- 新建一个专用 Google Cloud / AI Studio 项目，并在 AI Studio 或 Cloud Console 确认该项目处于 Free tier 且未关联任何 Billing Account。复用以前绑过结算的旧项目，即使没在 AI Studio 界面开结算，也可能触发计费。未绑结算时超额只报 429，不扣钱。
- Python 3（仓库脚本仅用标准库，无需 pip 安装）。

## 建 Key 并安全录入

1. 在 Google AI Studio 的 API Keys 页创建 Key。
2. Key 只进 Muse 的安全录入页，不要发聊天、不要截图、不要写进文件或仓库。
3. 在 Muse 里把 Key 注册成自定义连接器时用这些参数：provider 为 `gemini`，auth_scheme 为 `api_key`，placement 为 `custom_header:x-goog-api-key`，api_hosts 为 `generativelanguage.googleapis.com`。具体入口以你所用 Muse 版本的连接器设置或自定义连接器流程为准。

录入后凭据存在注册连接里，Muse 侧调用脚本拿的是代理凭据，真实 Key 不出现在脚本、命令参数和日志里。注册后在 Muse 里直接让它用 Gemini 干日常活即可，例如让它把一段公开资料发给 Gemini 摘要；Muse 会通过连接器调用，Key 不经过聊天。

## 调用

仓库脚本 `scripts/gemini_api.py` 是通用版，从环境变量 `GEMINI_API_KEY` 读 Key，适合自己在终端验证连通性。Muse 内调用走注册连接器，原理相同，但不要把 Muse 安全录入的 Key 拿出来填终端脚本。

终端验证时 Key 用无回显方式读入，不要把真实 Key 拼在命令行上（如 `GEMINI_API_KEY=xxx ...`），否则会落入 shell 历史记录：

```bash
read -r -s -p "GEMINI_API_KEY: " GEMINI_API_KEY && export GEMINI_API_KEY && echo
python3 scripts/gemini_api.py --prompt '只回复 OK'
python3 scripts/gemini_api.py --prompt-file prompt.txt --model gemini-3.5-flash-lite
```

脚本支持 `--model`、`--prompt`、`--prompt-file`、`--system-file`、`--temperature`、`--max-output-tokens`，输出 JSON 含 `model`、`text`、`usage`、`finish_reason`。需要走代理的环境里，脚本走标准库 urllib，会读取 `HTTPS_PROXY` 环境变量。

接口形态：

```text
POST https://generativelanguage.googleapis.com/v1beta/models/<model>:generateContent
Header: x-goog-api-key: <Key>
Body: {"contents": [{"parts": [{"text": "..."}]}]}
```

## 免费层额度

2026 年 12 月（Asia/Shanghai）观察值，不是官方承诺，以自己项目在 AI Studio 的 Rate Limit 页为准。额度按项目算，不按 Key 算，多建 Key 不增加额度。观察到每天太平洋时间午夜重置。

- Helium、Hydrogen、3.8 Flash：各约 5 次/分钟、25 万 tokens/分钟、20 次/天。
- 3.5 Flash-Lite 与 3.1 Flash-Lite：观察到约 10 到 15 次/分钟、25 万 tokens/分钟、500 次/天；两个版本是各自计算还是合并计算未核实，以 Rate Limit 页显示为准。
- Carbon、Neon 免费层没有，付费层才有。

模型简称与实际 Model ID 以官方 Models 页为准，例如 Flash-Lite 的 ID 是 `gemini-3.5-flash-lite`。所以日常分担主力是 Flash-Lite，Hydrogen 和 Helium 留给关键时刻。

## 故障处理

- 503 UNAVAILABLE：模型高负载。等一会儿重试或换一个免费模型。2026-12-22 实测撞过几次，一分钟内恢复。
- 429：限流或日额度用完。不要循环重试，等重置或换模型。
- 401/403：Key 被拒。先查请求是否带了 Key、主机和放置位置对不对，再考虑换 Key。
- 400 地区不支持：出口 IP 在受限地区，换支持地区的出口，重试没用。
- 404：模型名错误或已下线，去官方 Models 页核对 Model ID。
- `finish_reason` 不是正常结束（如安全策略拦截）：回复可能为空或截断，调整输入内容，不要原样重试。

## 隐私

免费层内容可能被 Google 用于改进产品。私密内容不要走这条路线，只发技术审查、公开资料摘要这类内容。
