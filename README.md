# Olist 电商经营分析

**延迟订单低评分率为 54.0%，准时订单为 9.2%，相差 44.8 个百分点。** 低评分指订单平均评分不超过 2 分，低评分率以有评价的订单为分母。

![Olist 履约分析：延迟订单低评分率 54.0%，准时订单 9.2%](outputs/figures/delivery_low_review_rate.png)

[在线体验配送线路看板](https://zzysgqt.github.io/olist-ecommerce-analytics/) · [查看跨州配送线路风险案例](case_studies/delivery_route_risk/README.md) · [查看履约分析与指标口径](docs/delivery_review_findings.md)

这是一个以巴西 Olist 公开订单数据为基础的 SQL 分析项目。我从 9 张原始 CSV 建立 SQLite 数据库，先处理表粒度、重复连接和客户身份等数据问题，再完成经营趋势、客户、商品卖家和履约体验四个主题的分析。Python 只用于数据导入、结果校验和图表输出，主要业务计算保留在 SQL 中。

**快速导航：** [主要结论](#主要结论) · [关键处理](#分析过程中的关键处理) · [本地复现](#本地复现) · [分析边界](#分析边界) · [查看完整经营仪表盘](outputs/figures/olist_business_dashboard.png)

## 我想回答的问题

- 订单规模和客户支付金额如何变化，月度峰值由订单量还是客单价推动？
- 平台复购规模有多大，客户多久再次购买，哪些 RFM 客群值得优先运营？
- 哪些品类和卖家贡献主要商品销售额，供给是否过度集中？
- 配送延迟与低评分是否同时出现，控制订单结构后关系是否仍存在？

## 主要结论

1. **2017-11 是可比月份中的订单峰值。** 已送达订单 7,289 笔，环比增长 62.77%；同期客单价并非最高，因此支付金额峰值主要由订单量推动。数据中没有活动和流量字段，不能进一步断言是促销造成的。
2. **历史窗口内的复购客户比例为 3.00%。** 93,358 名已送达客户中，2,801 人至少购买两次。30 天内的相邻订单占 50.13%，但其中不少发生在同一天，可能包含拆单或连续下单，不能全部解释为商品消耗后的复购。
3. **商品和卖家结构都存在头部，但并非单点依赖。** `health_beauty` 贡献 9.33% 的商品销售额；第一名卖家只占 1.72%，而约 4.28% 的卖家合计贡献 50%。
4. **延迟与低评分有明显关联。** 96,470 笔可比较订单的延迟率为 8.11%；延迟订单低评分率为 53.99%，准时订单为 9.19%。在不同订单结构内方向仍一致，但观察数据只能说明相关，不能证明因果。

详细数字、口径和业务解释见：

- [月度经营趋势](docs/monthly_kpi_findings.md)
- [客户复购、留存与 RFM](docs/customer_analysis_findings.md)
- [商品品类与卖家结构](docs/product_seller_findings.md)
- [履约质量与客户评价](docs/delivery_review_findings.md)

## 延展案例：跨州配送线路风险分析

在整体履约分析基础上，我继续把订单下钻到“卖家州 → 客户州”线路层面，综合延迟订单数、延迟率、平均延迟天数和低评分率确定排查顺序。结果显示，**SP → RJ 应作为第一优先排查线路**；**SP → SP** 虽然延迟率低于整体水平，但延迟订单绝对数量最多，更适合持续进行规模监控。

这个案例包含可复现 SQL、结果校验、5 张静态图、离线 ECharts 数据大屏和答辩演示文稿：

- [查看完整案例](case_studies/delivery_route_risk/README.md)
- [在线体验配送线路看板](https://zzysgqt.github.io/olist-ecommerce-analytics/)
- [打开数据大屏源码](case_studies/delivery_route_risk/dashboard.html)

![跨州配送线路经营看板](case_studies/delivery_route_risk/figures/dashboard_preview.png)

## 分析过程中的关键处理

- 逐表确认“一行代表什么”，检查候选键、缺失值和订单生命周期冲突；
- 将商品、支付和评价明细分别聚合为“一笔订单一行”，再连接 `orders`，避免多对多连接重复计算金额；
- 用 `customer_unique_id` 识别跨订单的真实客户，而不是把每次下单使用的 `customer_id` 当作同一个人；
- 用月份覆盖审计剔除不完整月份，只比较 2017-02 至 2018-07；
- 在履约分析中按单商品、多商品单卖家、多卖家分层，检查订单复杂度是否改变结论方向；
- 对缺少品类翻译、评价或支付记录的订单保留标记，不在没有证据时直接删除。

## 数据与指标口径

数据来自 [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)，覆盖约 10 万笔匿名订单。核心经营分析通常限定 `order_status = 'delivered'`。

项目中的三个金额概念不混用：

- `product_value`：商品明细中的售价合计，不含运费；
- `payment_value`：客户实际支付金额；
- 利润：数据缺少商品成本、平台费用、营销费用和完整退款信息，因此不计算。

原始 CSV 和本地 SQLite 数据库不提交到 Git；仓库保留建库脚本、全部 SQL、结果表和仪表盘。

## 项目结构

```text
olist-ecommerce-analytics/
├── data/
│   ├── raw/                 # Kaggle 原始 CSV（本地）
│   └── processed/           # SQLite 数据库（本地）
├── docs/                    # 分析报告、数据字典和业务背景
├── case_studies/
│   └── delivery_route_risk/ # 跨州配送线路延展案例、图表、大屏与演示文稿
├── outputs/
│   ├── figures/             # 仪表盘
│   └── tables/              # 仪表盘对应的结果表
├── scripts/
│   ├── build_database.py
│   ├── run_query.py
│   ├── create_portfolio_dashboard.py
│   └── validate_project.py
├── sql/                     # 数据审计、指标层和专题分析
├── requirements.txt
└── README.md
```

## 本地复现

使用 Python 3.11，在 Windows PowerShell 中进入项目根目录：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

从 Kaggle 下载数据，将 9 个 CSV 放到 `data/raw/`，然后运行：

```powershell
python scripts/build_database.py
python scripts/create_portfolio_dashboard.py
python scripts/validate_project.py
```

也可以单独执行任意查询：

```powershell
python scripts/run_query.py sql/24_delivery_review_relationship.sql
```

成功后会生成 `data/processed/olist.db` 和 `outputs/figures/olist_business_dashboard.png`。校验脚本会重新执行仪表盘底层 SQL，并逐表核对数据库结果与仓库中的 CSV。

## 分析边界

- 数据是 2016–2018 年的历史快照，不能代表 Olist 当前经营状况；
- 数据集起止日期之外的购买不可见，客户分析存在观察窗口截断；
- 没有流量、营销活动、成本与完整退款数据，不能计算转化率、活动增量或利润；
- 订单状态和时间字段存在少量冲突，项目保留审计结果而不擅自修正原始记录；
- 延迟和低评分之间是观察到的相关关系，不是因果识别结果。
