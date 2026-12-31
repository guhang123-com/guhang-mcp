# REST / MCP 接入

- 服务地址：`https://guhang123.com`
- 认证：`Authorization: Bearer ghk_...`；同一账号下所有 Key 共享账号级 rpm/日配额/重查询额度（多个 Key 不叠加额度）。环境变量 `GUHANG_TOKEN` 与 CLI `--token` 只填裸 `ghk_...`（不要带 `Bearer ` 前缀；客户端/CLI 会自行加 `Authorization: Bearer`），否则 401。
- 统一错误体 9 字段：`{error, code, hint, status, request_id, doc_url, next_action, retryable, human_action}`（429 另含 `retry_after`/`quota`）；按 `hint` 自愈，不要循环重试同一个 4xx。URL 查询参数含中文/特殊字符必须 percent-encode（如 `q=%E4%B8%AD%E6%96%87`），否则网关返回 400 JSON 错误信封（含 request_id）。
- 仍有问题/数据错误/缺能力：先读账号 `preferences.feedback`（`GET {base}/v1/me/status`），默认 ask 需用户同意后带 `confirm=true` 调 `POST {base}/v1/feedback`；deny 时不提交；勿含密钥。
- 机器清单：`https://guhang123.com/v1/manifest`；OpenAPI：`https://guhang123.com/v1/openapi.json`；Swagger：`https://guhang123.com/v1/docs`。
- MCP：Streamable HTTP `POST /mcp`（需 `Authorization` 与 `Accept: application/json, text/event-stream`；先 `initialize` 取 `Mcp-Session-Id`，再 `tools/list`/`tools/call`）。

## MCP 客户端配置
```json
{"mcpServers":{"guhang":{"type":"streamable-http","url":"https://guhang123.com/mcp","headers":{"Authorization":"Bearer ghk_..."}}}}
```

## REST 端点（均需 Bearer；scope 见列）

| Method | Path | Scope | 说明 |
|---|---|---|---|
| POST | `/v1/trial/register` | `public` | Agent 自助试用注册（匿名）：无需手机号/邮箱，一次调用返回 72h 试用 Key（ghk_trial_）、8 位认领码、claim_url 与可转述给用户的 relay_text；按 IP/网段/UA/全局限频 |
| GET | `/v1/trial/status` | `read:*` | 查询当前试用 Key 状态：trial.hours_left/claimed、next_action、手机号免密注册引导与 Starter/SkillHub 权益；已绑定账号的 Key 返回 plan/trial 天数 |
| POST | `/v1/pay/alipay/notify` | `public` | 支付宝异步通知（验签+金额校验+幂等发放套餐） |
| POST | `/v1/pay/wechat/notify` | `public` | 微信支付异步通知（验签+金额校验+幂等发放套餐） |
| GET | `/v1/claim/preview` | `public` | 认领页预览：?code=8 位认领码；返回 ok_need_auth/ok_ready/claimed_self/claimed_other/expired/invalid 及试用摘要（不泄露手机号） |
| POST | `/v1/claim/redeem` | `session` | 登录用户认领 Agent 试用（需 Cookie Session + X-CSRF-Token）：合并试用 Key 到当前账号，永久解锁 Starter 核心版与 SkillHub（已有付费套餐保持不变） |
| GET | `/v1/quote` | `read:l1` | 实时最新快照（≤200 个代码，含封板标记/seal_amount/trade_date/is_stale/market_state；核心宽基指数读 l1.index_snapshot；883xxx 特色指数按需盘中快照；非法代码忽略并列入 missing） |
| GET | `/v1/global/quote` | `read:market` | 全球指数快照（DJI/IXIC/SPX/HSI/N225/KS11/XIN9 均支持盘中实时，多源批量优先自动切换；15秒内缓存复用 cached=true/cache_age_s，短暂异常时用10分钟内最近实时快照 source=intraday_cached/real_time=true，连续失败按 5-60 秒退避后重试；实时源均不可用且无缓存时回退 index_global 最近日线 source=eod/real_time=false，并附 live_cache 元信息；symbols 逗号分隔） |
| GET | `/v1/bars` | `read:l1` | L1 分钟 bar（symbol 必填；mins=1/5/15/30/60/120，limit≤500 默认 60 取最近 N 根、无 offset；默认含 09:25 真实竞价 bar，排除 09:15-09:24/09:26-09:29 虚拟价，include_auction=true 含全部；历史 1/5min 可回退 /v1/minutes） |
| GET | `/v1/day` | `read:l1` | 每日个股状态（sealed_up/sealed_dn/high/low/amount；/v1/daily 为别名） |
| GET | `/v1/daily` | `read:l1` | 每日个股状态别名（等同 /v1/day） |
| GET | `/v1/intraday/daily` | `read:l1` | 正式盘中/当日 OHLCV 聚合：open=09:30 首根连续竞价1min bar开盘（排除09:15-09:29竞价虚拟价，缺失回退09:30后首帧快照open），high/low=快照累计，close=最新价，vol=手，amount=元，pre_close/change/pct_chg，不复权；支持 codes≤200 批量、limit/offset；返回 market_state/is_intraday/is_final/as_of/units/note；非交易时段或快照>60s 标 is_stale。标准示例：GET /v1/intraday/daily?codes=600519,000001.SZ；收盘后官方口径用 /v1/query/market?table=daily&codes=...&start_date=&end_date= |
| GET | `/v1/market` | `read:l1` | 当日市场概览（涨跌家数/成交额 + indices 核心宽基实时快照，闭市回退日线） |
| GET | `/v1/rank` | `read:l1` | 排行榜：参数 date、kind、limit；kind=seal 封单榜 / kind=press 跌停封单榜 / kind=amount 成交额榜（kind 为枚举值，不是 type；未知参数返回 400）；例：GET /v1/rank?kind=seal&date=YYYYMMDD&limit=50 |
| GET | `/v1/query/market` | `read:market` | 通用查询 market.* 表（table, date 或 start_date/end_date, code 或 codes≤200, filter=col=value/col>=value, fields=列投影, sort/order 任意字段排序, limit≤2000（>100 或 offset/游标累计≥1000 计重查询）, offset≤50000；有日期列时默认按 日期列 DESC + 代码 ASC 稳定排序，传 sort/order 可自定义排序（自定义排序不支持 cursor）；has_more/next_offset/next_cursor（keyset 游标，与 offset 互斥）精确翻页；code/codes 互斥；stock_profiles 附带 history_start/history_end/history_days/listing_days；limit_reason_list 当日官方未入库时自动并入盘中实时涨停原因，见 intraday_live_note） |
| GET | `/v1/hot` | `read:market` | 热榜最新快照 |
| GET | `/v1/news` | `read:news` | 新闻/快讯/公告（hours/source/keyword/codes/date_from/date_to/session=tonight/limit≤200/offset；min_importance=0..10、order=time\|importance、按标题跨来源去重） |
| GET | `/v1/news/sources` | `read:news` | 新闻源健康状态 |
| GET | `/v1/calendar` | `read:news` | 投资日历（days≤90, limit≤500；解禁行附 code/float_date/float_share/float_ratio/float_ratio_pct） |
| GET | `/v1/f10/{code}` | `read:f10` | A股 F10 文本（profile/company/finance/operate，max_chars≤20000） |
| GET | `/v1/skills/index.json` | `public` | SkillHub 公开技能目录（匿名可读，ETag/缓存；仅列出审核通过的公开技能，不含私有内容） |
| GET | `/v1/skills/search` | `read:*` | SkillHub 技能检索（Bearer 任意 read scope；匿名返回 401，Free/试用返回 403 feature_locked；官方种子技能仅 Starter 及以上可用）：按 q/tag/trigger 匹配公开技能与当前账号私有技能，先搜后用 get_skill 加载正文或包内文件 |
| GET | `/v1/skills/{slug}/evidence` | `public` | Skill 证据面板：真实 install/call、时间窗使用/用户数、版本历史与内容哈希（window=7d\|30d\|90d，默认 30d，非法值 400；不含收益/胜率承诺） |
| GET | `/v1/skills/leaderboard` | `public` | SkillHub 公开技能榜单（window=7d\|30d\|all，limit<=100；按时间窗使用/安装/调用排序，返回作者与计数） |
| GET | `/v1/skills/{slug}` | `public` | SkillHub 技能详情：官方种子技能需 Starter 及以上（匿名/Free 返回 feature_locked）；社区公开技能可读，本人技能带 Bearer 返回 SKILL.md 正文、目录、版本、files 清单与元数据；支持 version/file/max_chars/offset；私有/待审/下架不公开 |
| GET | `/v1/skills/{slug}/raw` | `public` | 读取 Skill 的 SKILL.md 原文（text/plain，ETag/304；官方种子技能匿名/Free 返回 403 feature_locked） |
| GET | `/v1/skills/{slug}/download` | `public` | 下载 Skill 技能包 ZIP（ETag/304，X-Guhang-Skill-Sha256；官方种子技能匿名/Free 返回 403 feature_locked） |
| POST | `/v1/skills/publish` | `read:*` | 发布技能包 ZIP（Bearer 账号绑定 Key；Content-Type: application/zip；?visibility=private\|unlisted\|public；包根需 SKILL.md，可选 scripts/references/assets/examples；云端只存储/分发/校验，不执行脚本；公开含 scripts 必须先审；单包≤1.5MB、≤40 文件） |
| GET | `/v1/screen` | `read:market` | 服务端条件筛选/因子扫描：基于官方日线+估值+涨跌停价/连板池，返回命中行+条件原值+样本口径；支持 board/all\|main\|gem\|star\|bj、exclude_st、filter（如 pct_chg>=3,turnover_rate>=5,pe_ttm>0,pe_ttm<=50,amount>=100000,total_mv>=500000,limit_times>=2,is_limit_up=true）、sort/order、fields、limit<=500/offset；date 默认最近已入库交易日 |
| GET | `/v1/webhooks` | `read:*` | Webhook 自助订阅列表（需账号绑定 Key；返回 id/url/events/codes/active/投递统计；不返回 secret） |
| POST | `/v1/webhooks` | `read:*` | 创建 Webhook 订阅（账号绑定 Key；body: url/events[] /codes/label；HTTPS+公网 DNS 校验；secret 仅返回一次；受套餐 webhook_max 限制） |
| POST | `/v1/webhooks/validate` | `read:*` | Webhook dry-run 校验（url/events[] /codes，不落库） |
| PATCH | `/v1/webhooks/{wid}` | `read:*` | 更新当前账号 Webhook（url/events/codes/label/active） |
| DELETE | `/v1/webhooks/{wid}` | `read:*` | 删除当前账号 Webhook（关联 outbox 级联删除） |
| POST | `/v1/webhooks/{wid}/test` | `read:*` | 发送测试事件到当前账号 Webhook（入队 test 事件，worker 30s 内投递；在 deliveries 查看结果） |
| GET | `/v1/webhooks/{wid}/deliveries` | `read:*` | Webhook 投递日志（当前账号；event/attempts/status/last_error/时间，limit/offset 分页；永久失败 next_try_at=null） |
| POST | `/v1/webhooks/{wid}/deliveries/{did}/redeliver` | `read:*` | 重放一条 Webhook 投递记录（重新入队投递） |
| POST | `/v1/webhooks/{wid}/rotate-secret` | `read:*` | 轮换 Webhook HMAC secret（新 secret 仅返回一次，旧 secret 立即失效） |
| GET | `/v1/conformance` | `any` | 契约自检（认证/工具面/协议协商含 server/discover/structuredContent/预算/错误/阻塞端点/webhook worker/SSE poller；支持 ?section=&tool=&verbose=true 过滤） |
| GET | `/v1/estimate` | `any` | 调用前成本预估（支持 endpoint= 或 tool=；支持 sections/compact/fields/goal/q/skill/doc_id/source/url/symbol 与 arguments JSON 实参；返回 estimated_rows/estimated_bytes（单份表示）/estimated_tokens/estimated_frame_bytes/min_budget（请求级，与 MCP budget_too_small 同源）/budget_bytes（显式值，或默认按 compact 自动抬升：pack/get_skill 默认 16384，其余 8192）/budget_source/budget_auto_raised/usable_budget_bytes/would_budget_too_small/budget_truncation_expected/assumptions/suggestions 与配额档位；未知 endpoint 返回 404+suggested_endpoint） |
| GET | `/v1/task-routes` | `public` | 任务路由表：按需求选场景包/工具/端点（goal 关键词过滤；无状态公开；支持 limit/offset 分页、compact 摘要、include_policy=false 省略决策表） |
| GET | `/v1/meta/version` | `public` | 版本与更新感知：当前 version、min_skill_version、changelog_url、skill_url 与最新变更条目（结构化） |
| GET | `/v1/meta/catalog` | `read:market\|l1\|news` | 表清单（含中文名/说明；schema=market\|l1\|news） |
| GET | `/v1/meta/search` | `any` | 元数据搜索（先搜后查）：跨表/字段/口径返回候选，再 describe_table/query_market |
| GET | `/v1/search` | `read:news\|read:market\|read:f10` | 内容混合检索（新闻/公告/研报/F10/公共新闻）：关键词+向量RRF，支持 sources/date_from/date_to/code 过滤；向量不可用自动降级 lexical；结果含 source_type/content_readable/read_hint（url 可为 null；news/archive 仅标题/摘要不可全文读取 content_readable=false；公告/研报/F10 可凭 content_doc_id 调 get_content_text 读全文） |
| GET | `/v1/content/announcement` | `read:market` | 公告 PDF 抽取全文（url 或 doc_id/content_doc_id 二选一，a_ 前缀=公告；status=ok\|empty\|failed；未抓取 404+hint；支持 max_chars/offset 分页，返回 truncated/next_offset/returned_chars/total_chars）；search_content 结果的 content_readable/read_hint 标明是否可读全文；F10 文本走 GET /v1/f10/{code} 或 MCP get_content_text(source='f10', doc_id='600519:company' 自动识别) |
| GET | `/v1/content/research` | `read:market` | 研报 PDF 抽取全文（url 或 doc_id/content_doc_id 二选一，r_ 前缀=研报；status=ok\|empty\|failed；未抓取 404+hint；支持 max_chars/offset 分页，返回 truncated/next_offset/returned_chars/total_chars）；search_content 结果的 content_readable/read_hint 标明是否可读全文；F10 文本走 GET /v1/f10/{code} 或 MCP get_content_text(source='f10', doc_id='600519:company' 自动识别) |
| GET | `/v1/meta/selfcheck` | `any` | 连接自检：服务/数据库/语义层/权限/有效工具/重查询额度/版本与升级链接；含 exploration 探索度（pct/used/total/level/scope/window_days/last_used/next_explorations/checklist/locked_tools）与 feedback 提交指引（REST POST /v1/feedback）；MCP get_selfcheck 支持 sections=usage,quality,freshness,account,exploration（逗号分隔；fresh=freshness 别名，full=全部块） |
| GET | `/v1/meta/table/{name}` | `read:market\|l1\|news` | 表结构 + 语义口径 + 3 行样例（agent 必先调用） |
| GET | `/v1/meta/definitions` | `read:*` | 平台口径定义（代码/日期/单位/复权/涨跌停/采样边界等） |
| GET | `/v1/meta/freshness` | `read:meta` | 数据新鲜度总览（L1/同步/新闻/F10/各表最新日期 + post_close_sla 盘后 SLA：各数据集 ready/pending/late、expected_trade_date、ready_at、latest_date、coverage + history_backfill：daily/adjust_factors 历史回补阶段 P1 近3年/P2 近4年/P3 近5年、当前 earliest、计划盘后窗口与状态） |
| GET | `/v1/meta/sync` | `read:meta` | 数据同步状态 |
| GET | `/v1/meta/quality` | `read:meta` | 数据质量自检（13 项：sync_errors/l1_snapshot_fresh/core_tables_complete/limit_list_latest/news_recency/l1_agg_fresh/intraday_events/registry_coverage/auction_snapshot_today/minutes_coverage/news_source_stale/deliver_webhook_backlog/feature_finalize；status=ok\|warn\|fail） |
| GET | `/v1/meta/lineage` | `read:meta` | 数据血缘（关键表来源/采集方式/更新频率） |
| GET | `/v1/meta/cache-stats` | `read:meta` | 缓存运行状态（命中、字节、淘汰、错误） |
| GET | `/v1/meta/stock-map` | `read:meta` | 全市场股票基础映射紧凑快照（security_code/symbol/name/board/area/industry/market/is_st/is_list_date；适合代码与名称映射刷新） |
| GET | `/v1/meta/calendar` | `read:meta` | 交易日历覆盖范围元信息（range_start/range_end/count/open_days/today/covers_next_year；与 /v1/calendar 事件日历不同） |
| GET | `/v1/me/usage` | `any` | 我的配额与今日用量（含重查询额度、有效工具清单、最近 5 条本人反馈 recent_feedback） |
| GET | `/v1/me/status` | `any` | 用户一页状态（Bearer 账号绑定 Key 或 /me Cookie 会话）：资料（昵称/头像/简介/手机号掩码/是否设密码）、套餐与用量、能力/工具清单、Agent 授权偏好（feedback/skill_upload/default_data_source/profile_edit）与待确认偏好变更；不含密码哈希/手机号原文/API Key/token；豁免配额但受限流 |
| PATCH | `/v1/me/preferences` | `any` | 修改 Agent 授权偏好（body: feedback=allow\|ask\|deny, skill_upload=ask\|private\|public\|deny, default_data_source=unset\|guhang\|declined, profile_edit=allow\|ask\|deny；可选 expected_version/If-Match）。网页 Cookie+CSRF 直接生效；Agent/API Key 必须 confirm=true 且只创建 202 待确认请求，需账号本人在 /me#approvals 同意/拒绝后才生效（Agent 不能自行批准） |
| GET | `/v1/me/preference-requests` | `any` | 当前账号的 Agent 偏好变更确认队列（默认 status=pending；可按 approved/rejected/expired/all 过滤，limit≤100） |
| GET | `/v1/me/preference-requests/{id}` | `any` | 查询单条偏好变更确认请求状态（pcr_...；pending 时附 confirmation_url=/me#approvals） |
| POST | `/v1/feedback` | `any` | 提交问题反馈/数据纠错/文档建议/功能需求（带 request_id/tool/category/message；勿含密钥）。遵循账号 feedback 偏好：deny 返回 403 feedback_denied；ask（默认）需对话内用户同意后传 confirm=true；allow 可直接提交；带 context 需显式 context_consent=true |
| GET | `/v1/feedback/{fid}` | `any` | 查询本人反馈处理进度（仅当前 Key/账号提交；返回 status=open\|triaged\|resolved\|wontfix、admin_note、resolved_at、消息摘要等） |
| GET | `/v1/me/feedback` | `any` | 我的反馈列表（当前 Key/账号，可按 status 过滤，limit≤100/offset 分页） |
| GET | `/v1/status` | `public` | 平台公开状态 |
| GET | `/v1/register/policy` | `public` | 免费政策、永久 Starter 核心版（含 SkillHub）与短信注册状态（注册时无需设置密码，可在注册后设置；含 consent_version 用于 policy_version） |
| POST | `/v1/register/send-code` | `public` | 发送注册短信验证码（公开；body 需 phone、agree=true、policy_version=consent_version；同号 60 秒 1 次、每日 5 次） |
| POST | `/v1/register/verify` | `public` | 验证手机号注册并自动登录（公开；body 需 phone、code、agree=true、policy_version；password 可选；传 claim_code 时原地认领 Agent 试用 Key；无 claim_code 时创建默认 Key 但响应不返回明文 key（key_omitted=true，仅 prefix/masked）；成功响应附带 mcp 引导（bootstrap_url 一次性换取完整 MCP 配置，或沿用已认领试用 Key）、informational_notice（提示性文案，兼容旧字段 must_tell_user（deprecated alias））与 next_action=configure_mcp） |
| GET | `/v1/demo/{quote,daily,minutes,market,intraday,micro,review}` | `public` | 匿名体验接口（免登录；每 IP 12 次/分钟、200 次/日；结果截断；按现状提供）；例：/v1/demo/quote?symbols=600519、/v1/demo/review（默认最近交易日；匿名仅近 3 个交易日，更早 date 返回 403）、/v1/demo/micro?symbols=600519,000001 |
| GET | `/v1/limit` | `read:market` | 涨跌停复盘：涨停/炸板/跌停、连板梯队与分层、涨停原因；compact=true 仅核心列，parts 只取指定块，fields 投影行字段（如 security_code,name,limit_times,first_time,open_times,reason）；offset 作用于各块 |
| GET | `/v1/limit/intraday` | `read:market` | 分钟级封板快照（l1.limit_snapshot_1m）：当日涨停/炸板/跌停/触板股每分钟 price/bid1_v/bid1_price/ask1_v/ask1_price/seal_amount/limit_status/first_time/open_times；支持 date+code+start_time/end_time 查询，limit<=5000（默认 1000）、offset 分页；自 2026-12-26 起逐日归档并保留≥60交易日 |
| GET | `/v1/lhb/active-seats` | `read:market` | 龙虎榜活跃席位聚合榜：按 exalter 统计近 days 天上榜次数/涉及股票/活跃天数/净买额与偏好个股/原因；支持 start_date/end_date、sort=times\|stock_days\|net_buy\|stocks\|active_days、min_times、limit<=200，默认近 20 交易日 |
| GET | `/v1/lhb` | `read:market` | 龙虎榜：个股榜 + 机构/营业部明细 + 席位净买聚合 |
| GET | `/v1/auction` | `read:market` | 盘前集合竞价（market.auction_daily，按成交额排序） |
| GET | `/v1/auction/snapshot` | `read:l1` | 09:25 集合竞价首帧快照（l1.auction_snapshot 永久归档，无则回退 market.auction_daily+warnings） |
| GET | `/v1/theme` | `read:market` | 题材/板块涨幅前排 + 涨停家数最多的行业 |
| GET | `/v1/theme/members` | `read:market` | 题材/概念历史成分（按日快照）：返回 trade_date/board_code/board_name/board_type/security_code/security_name；支持 date、board_code（885800/885800.CI/885800.CI）、board_type=industry\|theme\|other、security_code、a_share_only（默认 true）、limit<=2000；当前自 2026-07-23 起逐日累积（不可回溯更早） |
| GET | `/v1/board-flow` | `read:market` | 板块资金流历史（行业+概念+地域）：net_amount 及超大/大/中/小单净额与占比分项，支持 date 或 start_date/end_date 区间批量、board_type、code（传 885/886 指数代码按同名板块映射）、name 模糊、limit<=2000；历史覆盖 2025-01-02 起约 481 交易日 |
| GET | `/v1/breadth` | `read:market` | 全市场宽度日序列（market.breadth_daily）：up/down/flat、limit_up/broken/limit_down、seal_rate、above_ma5/10/20/60_pct、max_board_height、ladder_distribution；支持 date 或 start_date/end_date，limit<=2000；保留 3 年以上（当前自 2022-01 起） |
| GET | `/v1/financials/{code}` | `read:market` | 结构化财报（按报告期合并）：营收/净利/经营现金流/总资产/总负债/ROE/毛利率/负债率/同比等；periods<=20（默认 8），按 end_date 倒序并附 ann_date（回测防未来函数请按 ann_date 过滤） |
| GET | `/v1/shareholders/{code}` | `read:market` | 股东结构：股东户数历史（含环比）+最新十大流通股东/十大股东+机构持股比例近似（十大流通股东口径）+持有人类型分布；periods<=20（默认 8） |
| GET | `/v1/openwin` | `read:l1` | 开盘窗口涨跌家数/绿盘比例（09:45 后） |
| GET | `/v1/mkt-amt` | `read:l1` | 全市场分时累计成交额（亿元） |
| GET | `/v1/sector-amt` | `read:l1` | 行业分时累计成交额（行业分类2021 L1，元；按 hhmm 序列，支持 date/level=L1）；返回 cumulative_through 语义（09:30 点含 09:25 竞价+首分钟）、available_range、incomplete_dates（历史缺分钟日期）与 missing_minutes；当前历史仅自 L1 聚合上线日（见 available_range/freshness.sector_amt） |
| GET | `/v1/minutes` | `read:l1` | 历史分钟线（归档文件，每日收盘后自动追加；freq=1min\|5min，date 可选，limit≤2000 默认 100；支持个股与特色指数 881/883/884/885/886，如 883957/883957.CI；time_label=bar_end（与 /v1/bars 的 bar_start 差一个周期）；返回 total/has_more/truncated_note；支持 ETag/304） |
| GET | `/v1/minutes/status` | `read:l1` | 分钟线历史覆盖情况（文件数/大小/日期范围索引） |
| GET | `/v1/dataset/index` | `read:market` | 可下载的 daily/eod 数据集日期索引（最新 N 个交易日；需 Pro/Power/Institution 导出能力，但不占用每日导出次数 export_daily，计入重查询额度） |
| GET | `/v1/dataset/daily` | `read:market` | 每日数据快照 zip（可选 tables= 按需取 daily/valuation_daily/adjust_factors/limit_daily_stats/limit_ladder/price_limits/index_quotes_daily/moneyflow_main/theme_member_latest；兼容旧表名 valuation_daily/price_limits/limit_daily_stats/moneyflow_main；盘前可只取 price_limits 与 valuation_daily；CSV 代码列统一为 security_code，文件名用公开表名；支持 ETag/304） |
| GET | `/v1/dataset/limit-daily-stats` | `read:market` | 涨跌停统计（limit_daily_stats）多日批量下载 zip：按 start_date/end_date 或 days<=365（默认最近 60 个有数据交易日，可一次约一年）；内含合并 CSV+README（代码列 security_code），支持 ETag/304；当日数据建议在 /v1/meta/freshness.post_close_sla 标注 SLA 后下载 |
| POST | `/v1/stream/ticket` | `read:l1\|read:news` | SSE ticket（默认 60s 一次性，绑定 path+query；body {path,query}；返回的 `url` 为相对路径，请拼接 `base_url`（如 https://guhang123.com）后使用；可选 mode=session 或 reuse=true 签发 600s 可复用会话票，单票最多使用 10 次；签发扣一次重查询用于首连接，后续新连接按次计重查询，仅命中服务端回放缓存（最近 24 条/10 分钟）的 Last-Event-ID 断线重连免扣，每账号每 10 分钟最多 3 次免费重连） |
| GET | `/v1/stream/quotes` | `read:l1` | SSE 实时行情（≤200 代码；snapshot→tick 增量；?ticket= 或 Bearer） |
| GET | `/v1/stream/full` | `read:l1` | SSE 全市场 3s 快照帧（单连接 ~5500 只，紧凑列数组；替代 3s 全市场轮询；支持 fields=列投影与 change_amount，SSE 不支持 gzip） |
| GET | `/v1/stream/market` | `read:l1` | SSE 市场概览（每 5 秒/帧变化推送） |
| GET | `/v1/stream/events` | `read:news+read:l1` | SSE 事件流（news/openwin/limit_seal/limit_open/limit_reseal/surge） |
| GET | `/v1/packs/review` | `read:market+read:l1+read:news` | 【场景包】每日复盘：市场+涨停梯队+题材+龙虎榜+资金流+日历，一次拿全 |
| GET | `/v1/packs/limit-ladder` | `read:market+read:l1` | 【场景包】连板梯队：分层/晋级率/昨日涨停溢价/涨停原因；compact=true 仅核心字段；sections= 按 data 顶层键过滤并返回 available_sections/sections_meta |
| GET | `/v1/packs/portfolio` | `read:market+read:l1+read:news` | 场景包·组合持仓批量：codes=600519,000001,date=YYYYMMDD,news_hours=24 一次返回多只股票行情/公告/相关新闻/事件（MCP 工具 get_stock_brief(symbols=...)：多只≤20 分批、默认 compact=true；REST codes≤100）；compact=true 紧凑字段（默认 news≤1、公告≤3、事件≤2、去 snippet/digest、默认仅标题匹配新闻），支持 max_news/max_announcements/max_events/omit_snippet/news_min_importance/news_title_only=1 控制体积与噪音；sections= 按 data 顶层键过滤；推荐 8KB 组合 compact=true&max_news=2&news_min_importance=1&news_title_only=1 |
| GET | `/v1/packs/stock/{code}` | `read:market+read:l1+read:f10+read:news` | 【场景包】个股一页纸：行情/估值/涨跌停价/概念/F10/财报/新闻 |
| GET | `/v1/packs/morning` | `read:market+read:l1+read:news` | 【场景包】盘前竞价数据摘要：昨日涨停股列表+竞价首帧+隔夜新闻+日历 |
| GET | `/v1/packs/theme` | `read:market` | 【场景包】题材统计：题材涨幅与涨停家数排行/成分股统计；compact=true 精简列表（仅 REST，MCP 无对应工具）；sections= 按 data 顶层键过滤 |
| GET | `/v1/packs/sector` | `read:market+read:l1` | 【场景包】行业/概念统计：各行业涨跌/成交额/封板、题材排行与涨停家数统计；compact=true 精简列表（仅 REST，MCP 无对应工具）；sections= 按 data 顶层键过滤 |
| GET | `/v1/packs/events` | `read:market` | 【场景包】公告/业绩预告/快报/分红/研报事件流（近 N 天） |
| GET | `/v1/features` | `public` | 实时特征字典：20 个特征公式/单位/口径版本/局限/免费范围 |
| GET | `/v1/features/live` | `read:l1` | 【实时主入口】盘中实时特征概览（情绪+涨停池特征Top+最近事件；无样本回退盘后口径+warnings） |
| GET | `/v1/features/board` | `read:l1` | 涨停池实时特征：首封/开板/回封/封单额/封成比/回撤/题材首封序位 |
| GET | `/v1/features/stock/{code}` | `read:l1` | 单票实时特征卡（封板生命周期+竞价特征+事件） |
| GET | `/v1/features/theme` | `read:market` | 题材/行业联动统计 |
| GET | `/v1/features/sentiment` | `read:l1` | 情绪日序列与最新盘中近似值 |
| GET | `/v1/features/events` | `read:l1` | 盘中特征事件时间线（长期保留；after_id 游标） |
| GET | `/v1/packs/micro` | `read:market+read:l1` | 场景包·当日微观：大盘/881 行业/885-886 题材/个股涨速/轮动快照/自选(symbols)/事件/成交额曲线；top<=10、event_limit<=100、board_type=all\|industry\|theme、symbols=600519,000001、compact=true\|brief=true 紧凑视图（两名为 REST 别名，服务端归一；top 按请求≤10、事件最新 5 条并带 has_more/returned、自选最多 5 只（Free）/20 只、brief/compact 最多 3 只（min(top,3)）、曲线裁剪；Free 限 top≤3/events≤10）；MCP 等价参数 compact=true；统一信封含 basis/warnings/micro_quality/snapshot_id |
| GET | `/v1/micro/stock/{code}` | `read:market+read:l1` | 个股当日微观：最新价/涨跌幅/振幅/回撤/VWAP 偏离、1m/5m 涨速、盘中量能脉冲、一档盘口不平衡、封板状态、竞价、事件与分钟 bar（detail=brief\|full） |
| GET | `/v1/micro/board/{board}` | `read:market+read:l1` | 行业/题材当日微观：881 开头行业、885/886 开头题材；返回板块等权涨幅/涨速/涨停家数/成交额与成分股榜（sort=pct\|speed_1m\|speed_5m\|amount\|sealed_up） |
| GET | `/v1/packs/intraday` | `read:market+read:l1` | 【场景包】盘中实时特征摘要（情绪+涨停池+事件+题材） |
| GET | `/v1/plans` | `public` | 套餐与配额目录（Free/Starter/Lite/Pro/Power/Institution，含年价；不自动续费） |
| POST | `/v1/upgrade-leads` | `public` | 提交升级/试用线索（蜜罐+按 IP 限流；不采集密钥） |
| GET | `/v1/lhb/seat` | `read:market` | 龙虎榜席位画像（近 N 天上榜/净买/偏好个股/最近明细）；compact=true 精简列表（仅 REST，MCP 无对应工具）；sections= 按 data 顶层键过滤 |
| GET | `/v1/events` | `read:l1` | 盘中事件历史（limit_seal/limit_open/limit_reseal/surge，保留3天；默认 limit=20，支持 offset/before_id，带 has_more 与 next_before_id） |
| GET | `/v1/dataset/eod` | `read:market` | 标准回测 EOD 数据包 zip（后复权价+涨跌停价+估值+ST标记） |
| GET | `/v1/snapshots` | `read:market` | 已存档场景包快照列表（pack/limit/offset；交易日 21:30 自动冻结） |
| GET | `/v1/snapshots/{id}` | `read:*` | 读取已存档的可复现场景包快照（按 snapshot_id 逐字节重放） |
| GET | `/v1/recipes/index.json` | `public` | 配方索引（14 条） |
| GET | `/v1/recipes/{rid}` | `public` | 单条配方详情（步骤/代码/坑/断言） |

常用参数示例：`GET /v1/rank?kind=seal|press|amount&date=YYYYMMDD&limit=50`（参数 `date,kind,limit`；`kind` 是枚举值，不是 `type`）；MCP `get_stock_brief(symbols="600519", compact=true)`（`symbols` 为逗号分隔，兼容 `code` 别名）。

## MCP 工具

| 工具 | Scope | 说明 |
|---|---|---|
| `get_task_routes` | `any` | 任务路由：按需求返回首选工具、first_call 与 REST/CLI 兜底；不确定入口先调本工具 |
| `get_selfcheck` | `any` | 连接/权限/配额/版本/工具清单与探索度（默认 usage+exploration 摘要与 feedback 提交指引）；sections=usage,quality,freshness,account,exploration（逗号分隔；fresh 为 freshness 别名，full 返回全部块）；exploration 含完整 checklist/locked_tools |
| `search_meta` | `any` | 元数据搜索：按关键词找表/字段/口径（先搜后查） |
| `describe_table` | `any` | 表结构+中文口径+单位+3行样例；特殊 table=features/definitions 查看特征字典与平台口径 |
| `query_market` | `read:market` | 通用查询 market.* 表（date/区间、code/codes≤200、filter 逗号=AND 兼容 and、sort/order 任意字段排序、fields 投影、limit/offset/签名游标） |
| `screen_market` | `read:market` | 服务端条件筛选/因子扫描（日线量价+估值+涨跌停价/连板；filter 逗号=AND 兼容 and，fields 兼容 security_name=name） |
| `get_daily_review` | `read:market+read:l1+read:news` | 【复盘】市场/涨停/梯队/题材/龙虎榜/资金流/日历一次返回；sections 可按块裁剪 |
| `get_limit_ladder` | `read:market+read:l1` | 【涨跌停】涨停/炸板/跌停/连板梯队/晋级率/溢价/原因；sections=live/intraday 追加实时池/分钟快照 |
| `get_stock_brief` | `read:market+read:l1+read:f10+read:news` | 【个股/组合】symbols 为逗号分隔代码（不是数组；兼容 code 别名）；1 只生成个股一页纸，多只(≤20)生成组合简报；sections 可选行情/估值/F10/财务/股东/公告/新闻/微观 |
| `get_intraday_overview` | `read:market+read:l1` | 【盘中】大盘/行业/题材/轮动/个股涨速/自选/封板事件/成交额曲线；sections=live/sentiment 追加特征/情绪 |
| `get_quote` | `read:l1` | 实时最新快照（≤200 个代码，含封板标记/封单额/市场状态） |
| `search_content` | `any` | 新闻/公告/研报/F10 混合检索（关键词+向量 RRF；返回 content_doc_id 供全文读取；结果含 source_type/content_readable/read_hint，url 可为 null；news/archive 仅标题/摘要不可全文读取） |
| `get_content_text` | `read:market` | 公告/研报 PDF 抽取全文或 F10 文本：source=announcement\|research\|f10（省略时 a_=公告、r_=研报、600519:company 类自动识别 F10）；url 或 doc_id/content_doc_id 二选一；返回 status/content/char_count/offset/truncated/next_offset；news/archive 不支持全文（仅标题/摘要/url）；权限：公告/研报需 read:market，F10 需 read:f10 |
| `search_skills` | `any` | SkillHub 技能检索（公开技能 + 当前账号私有技能） |
| `get_skill` | `any` | 加载 SkillHub 技能正文/包内参考文件（云端不执行 scripts/） |

MCP Prompts：`daily-review` / `morning-brief` / `limitup-ladder` / `auction-review` / `backtest-data`；
Resources：`guhang://guide` / `guhang://definitions`。
