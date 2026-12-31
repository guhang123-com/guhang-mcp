# 任务路由（需求 → 首选入口）

返回字段：`primary_tool` / `primary_endpoint` 为首选，`fallback_tools` 为下钻，`scope` 为所需权限，`notes` 为边界。
也可调用 `GET /v1/task-routes?goal=...` 或 MCP `get_task_routes` 获取结构化结果。

| 任务 | 样例问句 | 首选工具 | 首选端点 | 备用/下钻 | scope | 边界与注意 |
|---|---|---|---|---|---|---|
| 每日复盘 / 收盘数据统计 | 今天A股收盘复盘 / 查询今天市场涨跌家数与成交额 / 查询某日涨停/炸板/跌停统计 / 看今天题材、龙虎榜、资金流与日历 | `get_daily_review` | `GET /v1/packs/review` | `get_limit_ladder`, `search_content`, `query_market` | `read:market+read:l1+read:news` | 首选每日复盘包，一次返回市场/涨停/题材/龙虎榜/资金流/日历；sections 可用 market,limits,themes,lhb,moneyflow_top,calendar；先看 quality.status/usable 与 warnings。 |
| 涨停 / 炸板 / 跌停 / 连板梯队 | 查询今天连板梯队和晋级率 / 昨日涨停今日溢价 / 查询涨停原因和炸板池 / 看今天封板/开板/回封 | `get_limit_ladder` | `GET /v1/packs/limit-ladder` | `get_daily_review`, `query_market` | `read:market+read:l1` | 连板梯队包同时覆盖涨停/炸板/跌停、晋级率、昨日涨停溢价和原因；sections 可用 ups,broken,downs,ladder,summary,promotion,yesterday_premium，追加 live/intraday 补实时涨停池或分钟封板快照。 |
| 个股一页纸 / 多股批量简报 | 查询 600519 的行情、估值、F10、财报和公告 / 看看我这 10 只持仓今天的公告和异动 / 个股基本面摘要 / 查询某只股票的概念和近期上榜 | `get_stock_brief` | `GET /v1/packs/stock/{code}` | `get_quote`, `search_content`, `query_market` | `read:market+read:l1+read:f10+read:news` | symbols 传 1 只生成个股一页纸（sections=quote,valuation,f10,financials,shareholders,news,announcements,micro；基本面/财务/业绩/公告/财报/估值均用本工具），传多只（≤20）生成组合简报（sections=stocks,counts,missing,market_state 等）；更多持仓用 REST /v1/packs/portfolio。 |
| 技能 / SkillHub / 方法模板 | 找一个每日复盘技能 / 加载技能里的参考文档 / 看看有哪些官方技能 | `search_skills` | `GET /v1/skills/search` | `get_skill` | `any` | 先 search_skills 检索，再 get_skill 读取正文或 references；发布/管理技能走 REST /v1/skills/publish 或 CLI。 |
| 盘中总览 / 当日微观 / 题材轮动 | 现在大盘、行业和题材涨跌速怎么样 / 今天哪些个股 5 分钟涨速最快 / 看看封板/开板/急拉事件和成交额曲线 / 现在市场情绪和封板率怎么样 | `get_intraday_overview` | `GET /v1/packs/micro` | `get_limit_ladder`, `get_quote`, `get_daily_review` | `read:market+read:l1` | 当日微观总览：大盘+行业+题材+轮动+个股涨速+自选+封板/急拉事件+成交额曲线；sections=live/sentiment 追加实时特征/情绪；非交易时段自动回退最近口径并写 warnings。 |
| 实时行情快照 | 600519 现在多少钱 / 查 600519 和 000001 最新价 / 批量看自选股行情快照 | `get_quote` | `GET /v1/quote` | `get_stock_brief`, `get_intraday_overview` | `read:l1` | 轻量批量实时快照，symbols≤200；需要公告/财务/F10 用 get_stock_brief；全市场概览用 get_intraday_overview。 |
| 条件筛选 / 因子扫描 | 筛选涨幅大于5%且换手率大于5%的股票 / 找连板数>=2且成交额大于2亿的股票 / 按PE和市值筛选主板股票 | `screen_market` | `GET /v1/screen` | `query_market`, `get_stock_brief` | `read:market` | 服务端条件筛选：官方日线量价+估值+涨跌停价/连板；filter 逗号分隔如 pct_chg>=3,turnover_rate>=5；不构成投资建议。 |
| 题材 / 行业统计 | 查询今日题材涨停家数排行 / 哪些行业涨停最多 / 行业涨跌与成交额统计 / 题材成分股 | `get_daily_review` | `GET /v1/packs/review` | `get_intraday_overview`, `query_market` | `read:market+read:l1+read:news` | 盘后题材/行业用 get_daily_review(sections='themes')；盘中实时轮动用 get_intraday_overview；历史成分和资金流明细走 query_market 或 REST /v1/theme/members、/v1/board-flow。 |
| 龙虎榜 / 营业部与机构席位 | 查询今天龙虎榜 / 机构专用席位近期上榜统计 / 营业部席位画像 / 活跃席位榜 | `get_daily_review` | `GET /v1/packs/review` | `query_market`, `get_stock_brief` | `read:market+read:l1+read:news` | 单日榜单摘要用 get_daily_review(sections='lhb')；席位画像/活跃席位榜/全量逐行用 REST /v1/lhb、/v1/lhb/seat、/v1/lhb/active-seats 或 query_market lhb_list/lhb_inst。 |
| 新闻 / 公告 / 研报 / F10 检索 | 最近机器人新闻 / 茅台最近分红公告并读原文 / 关于 AI 算力的研报 / 今天有什么宏观数据 | `search_content` | `GET /v1/search` | `get_content_text`, `get_stock_brief`, `get_daily_review` | `read:news\|read:market\|read:f10` | search_content 覆盖 news/anns/research/f10/archive；返回 content_doc_id 后用 get_content_text 读全文；日历/解禁走 REST /v1/calendar。 |
| 找表 / 字段口径 / 数据字典 | 哪个表有涨停原因 / 成交额单位是什么 / 全市场股票代码名称映射 / 交易日历覆盖到什么时候 | `search_meta` | `GET /v1/meta/search` | `describe_table`, `get_selfcheck`, `query_market` | `any` | 不要猜表名/字段：search_meta → describe_table → query_market；连接/权限/配额/质量/新鲜度摘要用 get_selfcheck；深度质量与血缘走 REST。 |
| 通用原始数据 / 回测取数 / 批量导出 | 取 120 只股票一个月日线 / 回测标准 EOD 数据 / 查复权因子和涨跌停价 / 批量导出每日数据集 | `query_market` | `GET /v1/query/market` | `describe_table`, `search_meta`, `get_stock_brief` | `read:market` | market.* 表用 describe_table + query_market（稳定排序、next_cursor 游标）；标准 EOD zip、分钟归档和批量数据集走 REST /v1/dataset/eod、/v1/minutes、/v1/dataset/*。 |
| 历史分钟线 / 分时明细 | 600519 昨天 1 分钟线 / 取 5min 历史数据 / 分时明细 | `` | `GET /v1/minutes` | `get_intraday_overview` | `read:l1` | 历史 1/5 分钟归档走 REST /v1/minutes；近 2 交易日 L1 分钟 bar 用 REST /v1/bars；MCP 侧可用 get_intraday_overview 看当日概况。 |
| 盘前简报 / 集合竞价 | 查询今天早盘行情与集合竞价数据 / 查询 09:25 竞价首帧 / 昨日涨停个股今日竞价数据 | `` | `GET /v1/auction/snapshot` | `get_daily_review`, `get_limit_ladder` | `read:market+read:l1+read:news` | 竞价首帧/明细走 REST /v1/auction/snapshot、/v1/auction；昨日涨停与日历可用 MCP get_daily_review(sections='limits,calendar')，隔夜新闻用 search_content。 |
| 连接自检 / 配额与权限 | 检查连接是否正常 / 我的 key 能调用哪些工具 / 我的 key 能用哪些工具、配额 / 剩余额度还有多少 | `get_selfcheck` | `GET /v1/meta/selfcheck` | `get_task_routes` | `any` | 返回连接、权限、配额、工具清单与版本；sections=quality,freshness 可附数据质量/新鲜度摘要。 |
| 盘中高频盯盘 / SSE 实时流 | 连续推送封板开板事件 / 订阅自选股实时行情变化 / 全市场 3 秒快照流 | `` | `SSE /v1/stream/events (ticket: POST /v1/stream/ticket)` | `get_intraday_overview` | `read:l1` | 高频推送走 SSE（非 MCP）：先 POST /v1/stream/ticket，再连 /v1/stream/{full,quotes,market,events}；MCP 侧可轮询 get_intraday_overview。 |

内容检索路由：看 `search_content` 结果的 `source_type/content_readable/read_hint`；`news`/`archive` 仅标题/摘要不可全文读取，公告/研报/F10 可凭 `content_doc_id` 调 `get_content_text` 读全文。

通用顺序：路由 → 场景包/主入口 → 缺字段先 `search_meta` → `describe_table` → `query_market` → 检查 `quality.status/usable` 与 `warnings/has_more`。
