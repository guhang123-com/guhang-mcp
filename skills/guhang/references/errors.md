# 错误码与自愈

| code | HTTP | 触发 | 自愈 hint |
|---|---|---|---|
| `unauthorized` | 401 | 缺少/无效/过期/被吊销的 API Key | 请求头加 Authorization: Bearer <ghk_...>；检查 key 是否被 revoke 或过期 |
| `invalid_ticket` | 401 | SSE ticket 已使用/过期/与 path+query 不匹配/伪造 | 重新 POST /v1/stream/ticket（60 秒一次性，绑定 path+query） |
| `forbidden_scope` | 403 | key 的 scopes 不包含该接口/工具所需权限 | 查看错误 hint 中缺失的 scope（read:l1/market/news/f10/meta）；换用具备该权限的 Key，或查看 /pricing#lead 了解套餐权限 |
| `rate_limited` | 429 | 超过 rpm 或日配额 | 读取 Retry-After 秒后再试；降低 limit / 减少并发；或查看 /pricing#lead 升级套餐 |
| `heavy_rate_limited` | 429 | 超过重查询独立限流（场景包 / 分钟线归档 / 大结果导出 / 大 limit / 大时间窗 / SSE / 内容检索） | 读取 Retry-After 与 X-Heavy-RateLimit-* 头；降低 limit/时间窗、缩小查询范围或稍后重试 |
| `busy` | 503 | 缓存装载繁忙或数据库连接池短暂过载 | 读取 Retry-After 后重试；降低并发/缩小查询范围 |
| `bad_date` | 400 | 日期格式非法或日期不存在（统一支持 YYYYMMDD 与 YYYY-MM-DD） | 改为 YYYYMMDD 或 YYYY-MM-DD（两种格式等价），例如 20261218 / 2026-12-18 |
| `bad_symbol` | 400 | 单代码校验失败（bars/minute/limit 等按单 symbol 查询）；/v1/quote 等批量接口会忽略非法代码并在 missing 中列出（HTTP 200） | 股票示例 600519 / 600519.SH / sh600519；特色指数示例 883957 / 883957.CI；重查询请检查 missing 列表 |
| `bad_request` | 400 | 参数缺失/格式非法/超范围（表名/枚举/limit/days/offset 等） | 按 hint 修正参数；表名只允许 [a-z0-9_]；越界参数不再静默截断而是返回 400 |
| `not_found` | 404 | 表不存在 / 该日期无数据（可能非交易日或尚未聚合） | 调用 /v1/meta/freshness 查看 trade_date 与最新数据日期；非交易日换最近交易日 |
| `no_matches` | 404 | 该日期有数据，但筛选/过滤条件无命中（如 /v1/screen、/v1/lhb 等） | 放宽或修正 filter/sort/日期条件后重试；先用 /v1/meta/freshness 确认日期已有数据；无命中不是服务异常 |
| `method_not_allowed` | 405 | 路径不支持该 HTTP 方法 | 数据查询端点均为 GET；POST 仅用于 /v1/stream/ticket、/v1/feedback、/v1/webhooks*、/v1/skills*、/v1/register/*、/v1/trial/register、/v1/claim/*、/v1/auth/*、/v1/account/*、/v1/upgrade-leads 等少量入口与 /mcp（/v1/apply 已 410） |
| `unsupported_media_type` | 415 | POST /v1/stream/ticket 或 POST /mcp 携带的 Content-Type 非 application/json（缺省 Content-Type 时按 application/json 处理） | 发送 header Content-Type: application/json |
| `payload_too_large` | 413 | 请求体超过 2MB 上限（统一返回错误信封） | 减小 JSON body；/mcp 超过 2MB 返回 JSON-RPC 413 |
| `query_timeout` | 504 | query_market 查询超过 5s statement_timeout | 缩小 date/code 范围、降低 limit，或改用 /v1/day\|/v1/quote\|/v1/limit 等专用端点 |
| `internal_error` | 500 | 平台内部异常（会带 request_id） | 稍后重试并保留 request_id 反馈给管理员；先查 /v1/status |
| `consent_required` | 400 | 注册/验证未同意协议或 policy_version 不匹配 | 先 GET /v1/register/policy 取 consent_version，再传 agree=true 与 policy_version=consent_version |
| `password_invalid` | 400 | 密码参数类型不合法（非字符串等）；长度/强度不符见 password_weak | 密码需为 8–64 位字符串且同时包含字母和数字，且不要与手机号相同 |
| `password_weak` | 400 | 密码强度不足（常见弱密码或包含手机号） | 使用 8–64 位含字母和数字的密码，避免与手机号相同或被常见弱密码命中 |
| `code_invalid` | 400 | 短信验证码错误、不存在或已使用 | 重新 POST /v1/register/send-code 获取新验证码（5 分钟有效） |
| `code_expired` | 400 | 短信验证码已过期（5 分钟有效） | 重新 POST /v1/register/send-code 获取新验证码（同号 60 秒 1 次） |
| `account_exists` | 409 | 该手机号已注册 | 请到 /me 用手机号+短信验证码登录（或 POST /v1/auth/send-reset-code → /v1/auth/sms-login）；免密账号无需密码，也无需重复注册/认领 |
| `sms_cooldown` | 429 | 验证码发送过于频繁或达到手机号/IP/全局日上限 | 读取 Retry-After 后再试；同号 60 秒 1 次、每日 5 次，同 IP 每日 20 次 |
| `sms_not_configured` | 503 | 短信服务未配置或暂不可用 | 改用邮件联系 support@guhang123.com 或稍后重试 |
| `upgrade_required` | 403 | 当前套餐额度或权限不足，需要升级更高套餐 | 查看响应 upgrade.plan_needed 与 /pricing#lead 了解升级档位与配额 |
| `feature_locked` | 403 | 当前套餐未包含该能力（SSE/完整特征/批量导出/快照回放等）或匿名/Free 访问 SkillHub 官方技能 | 查看 /v1/register/policy 与 /pricing 了解套餐；SkillHub 官方技能需免费注册 Starter 后解锁 |
| `too_many_streams` | 429 | SSE 并发连接数超过当前套餐上限 | 关闭空闲连接后重试；Free 不含 SSE，Pro 2 / Power 10 / 机构 30 |
| `too_many_full_streams` | 429 | 全市场 /v1/stream/full 每账号全局并发超过 2 条 | 关闭多余 full 连接，改用 /v1/stream/events 或 /v1/stream/market 聚合流 |
| `demo_rate_limited` | 429 | 匿名体验接口超过每 IP 12 次/分钟或 200 次/日 | 读取 Retry-After 后重试；手机号+验证码免密码注册即永久解锁 Starter 核心版（60 日历史、20 特征、SkillHub 私有/发布）；更高配额见 /pricing |
| `bad_phone` | 400 | 手机号格式不正确 | 填写 11 位中国大陆手机号（如 13800138000） |
| `csrf_invalid` | 403 | 跨站请求或缺少 CSRF 令牌 | 从官网同源页面提交；不要从第三方页面直接 POST |
| `invalid_params` | 400 | 参数缺失/类型不符/枚举或边界不合法（MCP 返回 JSON-RPC -32602 或 isError 信封） | 按 hint 的 param/allowed 修正；查看 tools/list inputSchema 或 /v1/openapi.json |
| `account_required` | 403 | 该操作需要账号绑定的 API Key（如 Webhook 自助管理） | 在 /me 登录后在页面复制/管理账号绑定的 Key（不要把 Key 发到对话）；独立 Key 不支持该操作 |
| `tool_not_loaded` | 409 | 旧客户端缓存了旧版 tools/list，调用了 v0.19 已移除的工具 | 重连/刷新 MCP 会话拉取 15 个新工具；或按 rest_fallback 改用 REST/CLI 入口 |
| `trial_disabled` | 503 | Agent 自助试用当前关闭（灰度维护） | 稍后再试，或让用户用手机号+验证码注册（免密码）永久获得 Starter 核心版与 SkillHub |
| `trial_rate_limited` | 429 | Agent 试用 Key 发放/查询过于频繁（单 IP、网段、UA 或全局每日上限） | 读取 Retry-After 后重试；单 IP 每日限领，可直接让用户手机号注册 |
| `trial_expired` | 410 | Agent 试用 Key 或认领码已过期（默认 72 小时） | 让 Agent 重新 POST /v1/trial/register 发起，或让用户用手机号+验证码注册（免密码）永久获得 Starter 核心版与 SkillHub |
| `claim_code_invalid` | 400 | 认领码格式/内容无效或对应试用已失效 | 核对 Agent 给出的 8 位大写字母/数字认领码；不要重复尝试超过 5 次 |
| `trial_claim_exists` | 409 | 该试用已被其他账号认领，或当前账号已认领过试用 | 同一手机号只能认领一个试用身份；如已认领请直接使用账号 Key |
| `claim_rate_limited` | 429 | 认领码尝试过多（5 次锁 10 分钟）或认领接口调用过于频繁 | 等待 Retry-After 后重试；确认认领码来自 Agent 的 /v1/trial/register 响应 |
| `session_required` | 401 | 需要登录 Cookie Session 的账号接口（如 /v1/claim/redeem、/v1/account/*）未登录或会话过期 | 先到 /me 登录；认领试用可打开 /claim 用手机号注册/登录 |
| `unavailable` | 503 | 服务启动中、数据库连接池暂不可用或依赖异常 | 读取 Retry-After 后重试；查看 /v1/status |
| `account_disabled` | 403 | 账号已被停用 | 通过邮箱 support@guhang123.com 联系管理员处理 |
| `account_locked` | 429 | 密码连续错误导致账号临时锁定 | 等待 Retry-After 后重试，或使用短信验证码重置密码 |
| `invalid_credentials` | 401 | 手机号或密码错误 | 核对手机号与密码；忘记密码可用短信验证码重置 |
| `wrong_password` | 403 | 当前密码不正确 | 核对当前密码后重试 |
| `login_rate_limited` | 429 | 登录/验证请求过于频繁 | 读取 Retry-After 后重试 |
| `key_limit_reached` | 409 | 账号 API Key 数量达到上限 | 删除不用的 Key 或升级套餐增加上限 |
| `last_key_active` | 409 | 尝试停用/删除唯一可用 Key | 先创建一个新 Key 再停用旧 Key |
| `key_not_found` | 404 | Key 不存在或不属于当前账号 | 在 /me 刷新 Key 列表后重试 |
| `label_invalid` | 400 | Key 标签为空或包含非法内容 | 标签长度 1–40 字符，避免控制字符 |
| `sms_phone_limit` | 429 | 同一手机号当日短信验证码次数达上限 | 明天再试或联系 support@guhang123.com |
| `sms_ip_limit` | 429 | 同一网络当日短信验证码次数过多 | 明天再试或更换网络 |
| `sms_global_limit` | 429 | 平台当日短信发送总量达上限 | 明天再试或联系 support@guhang123.com |
| `sms_send_failed` | 502 | 短信通道发送失败 | 稍后重试；持续失败请邮件联系 |
| `code_attempts_exceeded` | 429 | 同一验证码错误次数过多 | 重新获取短信验证码后再试 |
| `feedback_rate_limited` | 429 | 同一 Key 每日反馈数量达上限 | 合并重复反馈，明日再试 |
| `lead_rate_limited` | 429 | 升级线索提交过于频繁 | 稍后再试，或直接邮件联系 support@guhang123.com |
| `key_not_recoverable` | 409 | 仅保留掩码/旧版 Key 无法恢复明文（仍可正常调用） | 可新建 Key 用于复制/调试（不影响原 Key）；如确需替换当前 Key 再使用刷新（旧 Key 会立即失效） |
| `key_op_rate_limited` | 429 | Key 管理操作过于频繁 | 读取 Retry-After 后重试 |
| `reveal_rate_limited` | 429 | Key 明文查看过于频繁 | 读取 Retry-After 后重试 |
| `key_admin_disabled` | 403 | Key 被管理员停用 | 联系 support@guhang123.com 或新建账号 Key |
| `connect_unavailable` | 503 | 一键接入服务暂不可用 | 稍后重试，或到 /me 手动复制 Key 配置 |
| `connect_rate_limited` | 429 | 一键接入码发放过于频繁 | 读取 Retry-After 后重试 |
| `connect_code_invalid` | 400 | 一键接入码无效、已使用或已过期（部分场景冲突返回 409） | 在 /me 重新生成接入提示并重新读取 /v1/connect/bootstrap |
| `http_error` | 500 | MCP/网关通用错误（无更具体错误码时） | 读取 message/hint 与 request_id，稍后重试 |
| `invite_code_failed` | 500 | 邀请码生成失败（系统内部异常） | 稍后重试或联系 support@guhang123.com；注册时无效邀请码不阻断注册 |
| `invite_rate_limited` | 429 | 邀请绑定尝试过于频繁 | 稍后再试 |
| `invite_not_found` | 404 | 邀请码不存在或已失效 | 向邀请人重新获取邀请码 |
| `data_not_ready` | 409 | 该日期数据尚未生成/未到构建窗口（如 /v1/breadth、/v1/lhb、/v1/screen、/v1/board-flow 当日盘后尚未构建）；可重试，响应含 latest_available_date/available_range/retry_after | 按 Retry-After/retry_after 等待后重试（数据盘后构建完成即可用），或改用 latest_available_date/available_range 内已生成日期；非交易日换最近交易日 |
| `budget_too_small` | 400 | MCP per-call budget_bytes 低于保留最小业务字段所需值 | 将 budget_bytes 提高到错误信封 min_budget 以上（2048..65536），或缩小查询范围/fields |
| `conflict` | 409 | 资源状态冲突（重复创建/状态不允许当前操作） | 刷新当前状态后重试 |
| `gone` | 410 | 接口或资源已下线 | 查看 /v1/agent-guide.md 与 /changelog 获取替代入口 |
