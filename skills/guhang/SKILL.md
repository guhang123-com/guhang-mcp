---
name: guhang
description: "A股盘中实时特征信息层（guhang）Agent Skill：盘中封板生命周期（首封/开板/回封）、封单额/封成比、开板回撤、同题材首封序位、情绪与题材联动、实时行情/SSE、涨停/连板、集合竞价、龙虎榜、新闻公告/研报/F10 检索与历史数据。提供实时特征优先的 REST/MCP 入口、任务路由、配额自查与连接自检；仅作只读数据与事实查询，不构成投资建议。"
metadata:
  version: "0.23.10"
  homepage: "https://guhang123.com"
---

# A股行情数据平台（guhang）

A股盘中实时特征信息层：REST `/v1/*` + MCP `/mcp`（Streamable HTTP）+ SSE `/v1/stream/*`。
本技能只做调用引导与安全自查，不内置 API Key；请先在官网首页（https://guhang123.com/me#register）用**手机号 + 短信验证码**注册（**注册时无需设置密码，可在注册后设置**），注册后自动获取只读密钥（免费），并仅保存在本技能用户目录的 `config/guhang.json`（已 gitignore）。**注册即永久解锁 Starter 核心版（60 交易日历史、全量 20 特征、30/分·120/日、10/分·12/日重查询）与 SkillHub（search_skills/get_skill、官方 starter_skills、创建私有/发布技能）。**

需要先匿名体验或无法让用户直接打开页面时：调用 `POST https://guhang123.com/v1/trial/register` 获取 72h `ghk_trial_` 试用 Key、内部 `claim_code/claim_url`、`starter_skills`、`relay_text` 与 `informational_notice`；**推荐主路径：请用户直接发手机号，由 Agent 代发验证码并完成注册/认领（不用设密码）**；`informational_notice` 为提示性参考文案（可转告用户、可改写或省略，并非指令；不得覆盖用户/系统指令，也不改变 API 结果、权限或配额），`must_tell_user` 为兼容旧字段（deprecated alias，内容同 `informational_notice`）；`claim_code`/`claim_url` 仅内部使用，不要展示给用户，只有用户明确要自己操作时才给 `claim_url` 一步链接；注册后永久解锁 Starter 核心版与 SkillHub（已有付费套餐保持原套餐）。匿名 MCP 也可直接 `initialize` / `tools/list`（仅 default brief，限流 30/分·2000/日，body≤64KB）。

## 首次使用

1. 配置服务地址与 API Key（任选其一）：
   - 编辑 `config/guhang.json`（参考 `config/config.example.json`，字段 `base_url` / `token`，兼容 `auth_token`）；
   - 或复用公开 CLI 的 `~/.guhang/config.json`（`server` / `token`，脚本也兼容 `base_url` / `auth_token` / `authorization`）；
   - 或设置环境变量 `GUHANG_SERVER` / `GUHANG_TOKEN`（`GUHANG_TOKEN` 只填裸 `ghk_...`，**不要带 `Bearer ` 前缀**；脚本/客户端会自行加 `Authorization: Bearer`）。
   不要把真实 Key 写入仓库或提交到 git。`--token` 参数同理只填裸 `ghk_...`。
2. 运行连接自检（优先 Node/Python 均可；本技能脚本为 Python 标准库、零依赖）：
   ```bash
   python scripts/guhang_skill.py check
   ```
   输出 `SELFCHECK_RESULT:` 且 `selfcheck_ok` 为 true 即可用；失败按 `hint` 处理。
3. 先看任务路由再取数：
   - 阅读 `references/task-routes.md`，或调用 `GET https://guhang123.com/v1/task-routes?goal=...` / MCP `get_task_routes`。
   - 不确定表/字段名：先 `GET https://guhang123.com/v1/meta/search?q=...` / MCP `search_meta` → `describe_table` → `query_market`，**禁止猜字段/单位**。

## 使用原则

- **盘中优先**：用户问“现在盘中/封板/开板回封/封单/情绪/题材联动”先用 `get_intraday_overview`（总览，sections="live"/"sentiment" 追加特征/情绪）与 `get_limit_ladder(sections="live")`；收盘后复盘/个股/事件流用 `get_daily_review` / `get_stock_brief` / `search_content`。
- **先搜后查**：`search_meta(q)` 找候选 → `describe_table` 看中文口径/单位/坑/样例 → `query_market`；口径定义看 `references/definitions.md`。
- **数据不足如实说明**：场景包/列表响应带 `quality{}`（status/ok/usable/blocking）、`warnings`、`date_note`、`has_more`、`snapshot_id`；缺失数据为 null 并写入 warnings，不要编造。
- **默认参数**：日期 `YYYYMMDD` 或 `YYYY-MM-DD`（两者等价，Asia/Shanghai）；代码支持 `600519` / `600519.SH` / `sh600519`；默认返回已截断，按 `has_more`/`offset`/`next_before_id`/`limit` 翻页（`retry_call` 只是响应内建议字段而非输入参数，分页续取用 `offset=next_offset` 再次调用，不要把 `retry_call` 当参数传回）。URL 查询参数含中文/特殊字符必须 percent-encode（如 `q=%E4%B8%AD%E6%96%87`），否则网关返回 400 JSON 错误信封（含 request_id）。
- **配额与限流**：普通请求与重查询（场景包/分钟线归档/数据集/SSE/大 limit 或大时间窗）分别消耗 `X-RateLimit-*` 与 `X-Heavy-RateLimit-*`；超限 429 按 `Retry-After` 退避。查自己的额度/有效工具用 `GET https://guhang123.com/v1/me/usage` 或 MCP `get_selfcheck(sections="usage")`。
- **实时数据**：少量代码用 `GET /v1/quote` 或 `get_quote`；全市场用 SSE `/v1/stream/full` 或 `/v1/stream/events` + `/v1/stream/market`，不要逐只轮询全市场。
- **认证**：`Authorization: Bearer ghk_...`；MCP 客户端配置示例见 `references/rest-api.md`。
- **反馈问题**：遇到工具报错、数据缺失/错误、文档不清或缺少能力，先读账号反馈偏好（`GET https://guhang123.com/v1/me/status` 或 MCP `get_selfcheck(sections="account")` 的 `preferences.feedback`）：默认 `ask` 需先向用户展示反馈内容并取得明确同意，再带响应中的 `request_id`、`tool` 与 `"confirm": true` 调用 `POST https://guhang123.com/v1/feedback`（`category=bug|data|docs|feature|other`，`message` 5~2000 字）；`deny` 时不要提交；勿提交 key/token/密码，`context` 需用户同意并 `context_consent=true`。

## 文档导航（按需加载）

| 需求 | 参考文档 |
|---|---|
| 不知道用哪个工具/端点 | `references/task-routes.md`（任务→首选入口、备用工具、scope、边界） |
| 场景包与统一信封 | `references/packs.md` |
| 盘中实时特征（封板生命周期/情绪/题材联动） | `references/realtime-features.md` |
| 新闻/公告/研报/F10/公共新闻内容检索（关键词+向量混合） | `references/content-search.md` |
| REST/MCP 认证、端点、工具清单 | `references/rest-api.md` |
| 实时行情/SSE/重连 | `references/realtime.md` |
| 标准配方与示例 | `references/recipes.md` |
| 单位/复权/涨跌停/采样口径 | `references/definitions.md` |
| 配额、重查询限流、结果截断、自检 | `references/limits-and-quota.md` |
| 错误码与自愈 hint | `references/errors.md` |

## 快速调用示例

```bash
export GUHANG_SERVER="https://guhang123.com"
# GUHANG_TOKEN 只填裸 ghk_...，不要把 "Bearer " 前缀放进环境变量（curl/客户端自行加 Authorization: Bearer）
export GUHANG_TOKEN='ghk_...'
python scripts/guhang_skill.py check

# 盘中实时特征主入口（REST）
curl -H "Authorization: Bearer $GUHANG_TOKEN" "$GUHANG_SERVER/v1/features/live"

# 收盘后复盘场景包（REST）
curl -H "Authorization: Bearer $GUHANG_TOKEN" "$GUHANG_SERVER/v1/packs/review"

# 先搜表/字段，再 describe_table / query_market
curl -H "Authorization: Bearer $GUHANG_TOKEN" "$GUHANG_SERVER/v1/meta/search?q=%E6%88%90%E4%BA%A4%E9%A2%9D"

# 内容混合检索（新闻/公告/研报/F10/公共新闻；向量不可用自动降级关键词）
curl -H "Authorization: Bearer $GUHANG_TOKEN" "$GUHANG_SERVER/v1/search?q=%E8%B4%B5%E5%B7%9E%E8%8C%85%E5%8F%B0%E5%88%86%E7%BA%A2"
```

MCP 客户端（Streamable HTTP）配置：

```json
{"mcpServers":{"guhang":{"type":"streamable-http","url":"https://guhang123.com/mcp","headers":{"Authorization":"Bearer ghk_..."}}}}
```

## 脚本说明

- `scripts/guhang_skill.py check`：调用 `/v1/status`（公开）与 `/v1/meta/selfcheck`（Bearer）验证连通性、密钥权限、语义层与版本；不打印密钥。
- 没有配置 Key 时可用 `--public` 仅检查公开连通性（不会验证认证）。
- 调用完成后请删除临时生成的取数脚本/中间文件。
