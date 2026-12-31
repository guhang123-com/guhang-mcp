# 工具列表（15 个只读工具）

> 工具名称与描述以 `tools/list` 实时返回为准；所有工具只读，不提供交易、荐股或投资咨询。
> 任务入口：`get_task_routes` → `get_daily_review` / `get_limit_ladder` / `get_stock_brief` / `get_intraday_overview`。

- **`get_task_routes`**（any）：任务路由：按需求返回首选工具、first_call 与 REST/CLI 兜底；不确定入口先调本工具
- **`get_selfcheck`**（any）：连接/权限/配额/版本/工具清单与探索度（默认 usage+exploration 摘要与 feedback 提交指引）；sections=usage,quality,freshness,account,exploration（逗号分隔；fresh 为 freshness 别名，full 返回全部块）；exploration 含完整 checklist/locked_tools
- **`search_meta`**（any）：元数据搜索：按关键词找表/字段/口径（先搜后查）
- **`describe_table`**（any）：表结构+中文口径+单位+3行样例；特殊 table=features/definitions 查看特征字典与平台口径
- **`query_market`**（read:market）：通用查询 market.* 表（date/区间、code/codes≤200、filter 逗号=AND 兼容 and、sort/order 任意字段排序、fields 投影、limit/offset/签名游标）
- **`screen_market`**（read:market）：服务端条件筛选/因子扫描（日线量价+估值+涨跌停价/连板；filter 逗号=AND 兼容 and，fields 兼容 security_name=name）
- **`get_daily_review`**（read:market+read:l1+read:news）：【复盘】市场/涨停/梯队/题材/龙虎榜/资金流/日历一次返回；sections 可按块裁剪
- **`get_limit_ladder`**（read:market+read:l1）：【涨跌停】涨停/炸板/跌停/连板梯队/晋级率/溢价/原因；sections=live/intraday 追加实时池/分钟快照
- **`get_stock_brief`**（read:market+read:l1+read:f10+read:news）：【个股/组合】symbols 为逗号分隔代码（不是数组；兼容 code 别名）；1 只生成个股一页纸，多只(≤20)生成组合简报；sections 可选行情/估值/F10/财务/股东/公告/新闻/微观
- **`get_intraday_overview`**（read:market+read:l1）：【盘中】大盘/行业/题材/轮动/个股涨速/自选/封板事件/成交额曲线；sections=live/sentiment 追加特征/情绪
- **`get_quote`**（read:l1）：实时最新快照（≤200 个代码，含封板标记/封单额/市场状态）
- **`search_content`**（any）：新闻/公告/研报/F10 混合检索（关键词+向量 RRF；返回 content_doc_id 供全文读取；结果含 source_type/content_readable/read_hint，url 可为 null；news/archive 仅标题/摘要不可全文读取）
- **`get_content_text`**（read:market）：公告/研报 PDF 抽取全文或 F10 文本：source=announcement|research|f10（省略时 a_=公告、r_=研报、600519:company 类自动识别 F10）；url 或 doc_id/content_doc_id 二选一；返回 status/content/char_count/offset/truncated/next_offset；news/archive 不支持全文（仅标题/摘要/url）；权限：公告/研报需 read:market，F10 需 read:f10
- **`search_skills`**（any）：SkillHub 技能检索（公开技能 + 当前账号私有技能）
- **`get_skill`**（any）：加载 SkillHub 技能正文/包内参考文件（云端不执行 scripts/）
