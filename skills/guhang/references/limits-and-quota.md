# 配额、重查询限流、结果截断与自检

## 普通配额
- 同一账号下所有 Key 共享账号级 `rpm` 与 `day_cap`（多个 Key 不叠加额度）；响应头 `X-RateLimit-Limit/Remaining/Reset/Day-Limit/Day-Remaining`；
- `X-RateLimit-Reset` 为距当前分钟窗口重置的秒数，不是 Unix 时间戳；
- 4xx、304、权限失败、工具错误不计费（会退还预留）；成功请求才扣减；SSE ticket 计一次。

## 重查询独立限流（heavy tier）
- 场景包 `/v1/packs/*`、`/v1/minutes`、`/v1/sector-amt`、`/v1/dataset/daily|eod|limit-daily-stats`、`/v1/meta/quality`、`/v1/features/live|board`、`/v1/lhb/seat`、`/v1/lhb/active-seats?days>60|limit>50`、`/v1/lhb?inst_offset>=1000`、`/v1/snapshots*`、`/v1/screen?limit>100`、`/v1/limit/intraday?limit>2000`、`/v1/theme/members?limit>500`、`/v1/board-flow?limit>500|aggregate=true`、`/v1/breadth?limit>200`、`/v1/query/market` 游标深度>=1000、`/v1/micro/stock?detail=full`、`/v1/micro/board?limit>100`、SSE ticket/直连 SSE，以及大 limit/大时间窗查询（`search limit>20`、`feature_events>100`、`query_market>100`、`quote symbols>20`、`news>100` 或 `hours>168`、`bars>240`、`day>200`、`limit/rank/hot/theme>100`、`intraday/daily>200`、`lhb limit/inst_limit>100`、`auction>300`、`auction/snapshot>500`、`events>200`、`calendar>200` 或 `days>30`，或 `offset>=1000`）同时消耗普通配额与重查询额度；Free 的 events 先截断到 20 再判断；
- 响应头 `X-Heavy-RateLimit-*`；超限返回 429 `heavy_rate_limited` + `Retry-After`；
- 当前额度/剩余/有效工具/可用端点：`GET https://guhang123.com/v1/me/usage`（MCP `get_selfcheck(sections="usage")`），返回 `limits`、`quota`、`heavy_quota`、`entitlements`（`allowed_tools`/`blocked_tools`/`allowed_endpoints`）。

## 结果截断与翻页
- 列表端点返回 `limit`/`offset`/`has_more`；事件/新闻部分支持 `next_before_id` 稳定游标；分钟线返回 `total`/`has_more`/`truncated_note`；
- 场景包 `has_more`/`has_more_note` 标明 Top-N 截断；`events` 默认 20、`limit<=1000`（>200 计重查询；Free 先截断到 20）；内容检索 `/v1/search` `limit<=50`/`offset<=100`（>20 消耗重查询额度）；
- 截断时按提示翻页/缩小 date/code/时间窗；`retry_call` 是响应内的建议对象而非输入参数，分页续取请用 `offset=next_offset`（或 `next_before_id`/`files_offset`/`cursor`）再次调用，不要把 `retry_call` 当参数传回；不要假设默认页即全量；
- 紧凑模式：`/v1/packs/portfolio?compact=true`（quote 精简/空块省略，默认 news≤1/公告≤3/事件≤2，news 标题≤40 字并默认仅标题匹配；推荐 `compact=true&max_news=2&news_min_importance=1&news_title_only=1`，显式 `news_title_only=0` 可恢复标题+摘要匹配；支持 `max_news`/`max_announcements`/`max_events`/`omit_snippet`/`news_min_importance`）；`/v1/limit?compact=true&parts=ups&fields=security_code,name,limit_times,first_time,open_times,reason`（parts=ups,broken,downs,ladder,reasons；fields 仅投影指定字段）；`/v1/features/board?compact=true`；`/v1/packs/micro?brief=true`（约 6-7KB；MCP 场景包默认自动 16KB，显式 budget_bytes 或 compact=false 仍为 8KB）；
- 超过单次上限返回 400 + hint，不会静默截断。

## 连接自检与升级
- `GET https://guhang123.com/v1/meta/selfcheck`（MCP `get_selfcheck`）：数据库、语义层、definitions、最新 day_state、权限与有效工具、版本、升级链接，并含 `exploration` 探索度（`pct/used/total/level/scope/window_days/last_used/next_explorations/checklist/locked_tools`）与 `feedback` 提交指引；MCP `sections` 可用 `usage,quality,freshness,account,exploration`（逗号分隔；`fresh` 为 `freshness` 别名，`full` 返回全部块；`sections="exploration"` 返回完整能力 checklist 与 locked_tools）；
- Skill 安装：下载 Skill zip 解压到 `~/.agents/skills`（会得到 `guhang/` 目录），进入该目录运行 `python scripts/guhang_skill.py check`；
- Skill 下载：`https://guhang123.com/downloads/guhang-skill-0.23.10.zip`；变更日志：`https://guhang123.com/CHANGELOG.md`。
