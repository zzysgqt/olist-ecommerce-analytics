# Olist 电商经营分析

[English](README.en.md) · [**在线体验配送看板 ↗**](https://zzysgqt.github.io/olist-ecommerce-analytics/) · [线路分析报告](case_studies/delivery_route_risk/README.md) · [SQL 查询](sql/) · [本地复现](#本地复现)

![配送延迟率对比，SP → RJ 为 15.63%，70 条线路整体为 8.15%，SP → SP 为 6.29%](docs/cover.svg)

**如果本周只能排查一条配送线路，该选哪条？** 在巴西 Olist 的 99,441 笔历史订单中，圣保罗州内（SP → SP）延迟订单最多，但我建议先查圣保罗州发往里约热内卢州的订单（SP → RJ）。这条线路有 1,258 笔延迟，延迟率达 **15.63%**，接近入选线路整体水平的两倍。

我用 **SQL（SQLite）** 分析经营趋势、客户复购、卖家结构与配送体验，用 **Python** 导入 9 张原始表、校验结果并绘图，再用 **ECharts** 展示 70 条线路的风险差异。

[![配送线路交互看板，点击查看各线路的延迟规模、延迟率和低评分率](case_studies/delivery_route_risk/figures/dashboard_preview.png)](https://zzysgqt.github.io/olist-ecommerce-analytics/)

## 主要结论

| 业务问题 | 分析结果 | 复核依据 |
| --- | --- | --- |
| 哪个月的支付金额最高？ | 在可比月份中，2017 年 11 月支付金额和订单量同时见顶。已送达订单达 7,289 笔，环比增长 62.77%，客单价为 158.26，低于可比月份最高值 169.76。 | [月度趋势](docs/monthly_kpi_findings.md) · [SQL](sql/12_monthly_kpi.sql) |
| 有多少客户再次购买？ | 93,358 名有已送达订单的客户中，2,801 人至少购买两次，窗口内复购率为 **3.00%**。同日多单可能包含拆单。 | [复购与 RFM](docs/customer_analysis_findings.md) · [SQL](sql/15_customer_repeat_summary.sql) |
| 销售额集中在哪些卖家？ | 前 127 位卖家（约占 4.28%）合计贡献一半商品销售额，最大的单个卖家占 1.72%。 | [品类与卖家](docs/product_seller_findings.md) · [SQL](sql/23_seller_concentration.sql) |
| 延迟订单的评价如何？ | 在有评价的订单中，延迟组低评分率为 **53.99%**，准时组为 **9.19%**。按订单结构分层后，差异方向一致。 | [履约与评价](docs/delivery_review_findings.md) · [分层 SQL](sql/25_delivery_review_structure_control.sql) |

![Olist 电商经营仪表盘](outputs/figures/olist_business_dashboard.png)

## 配送线路排查建议

| 线路 | 订单数 | 延迟订单数 | 延迟率 | 延迟订单平均晚到 | 建议 |
| --- | ---: | ---: | ---: | ---: | --- |
| SP → RJ | 8,048 | 1,258 | 15.63% | 12.98 天 | 优先排查，进一步按月份和卖家拆分 |
| SP → SP | 30,313 | 1,907 | 6.29% | 6.48 天 | 持续监控延迟总量，关注高峰期变化 |

**为什么有两个延迟率？** 全站有 96,470 笔已送达且日期完整的订单，其中 7,826 笔延迟（**8.11%**）。为把订单归到唯一线路，线路分析排除了 1,275 笔多卖家订单，再剔除订单不足 100 笔的线路，余下 90,069 笔中有 7,345 笔延迟（**8.15%**）。

低评分指订单平均评分不超过 2 分，未评价订单不计入评分率分母。现有数据可以帮助安排排查顺序，无法确定延迟原因或承运商责任。

[线路 SQL](case_studies/delivery_route_risk/code/route_priority.sql) · [70 条线路明细](case_studies/delivery_route_risk/data/route_priority.csv) · [结果校验](case_studies/delivery_route_risk/data/validation_summary.txt) · [演示文稿](case_studies/delivery_route_risk/presentation/Olist跨州配送线路风险分析.pptx) · [离线看板源码](case_studies/delivery_route_risk/dashboard.html)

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
python scripts/validate_project.py
python scripts/create_portfolio_dashboard.py
```

也可以单独执行任意查询：

```powershell
python scripts/run_query.py sql/24_delivery_review_relationship.sql
```

成功后会生成 `data/processed/olist.db` 和 `outputs/figures/olist_business_dashboard.png`。校验脚本会重新执行仪表盘底层 SQL，并逐表核对数据库结果与仓库中的 CSV。

## 自动测试与发布

在项目根目录运行以下命令，只需 Python 标准库，无需下载原始订单。

```powershell
python -m unittest discover -s tests -v
```

测试使用模拟订单验证单卖家筛选、同一订单多条评价的处理和 100 单门槛，并检查低评分率分母、看板内嵌数据与 70 条线路明细。完整数据库核验仍需运行上面的 `validate_project.py`。

[GitHub Actions](https://github.com/zzysgqt/olist-ecommerce-analytics/actions/workflows/portfolio.yml) 在向主分支提交代码或发起合并请求时运行检查。主分支通过后，GitHub Pages 仅发布 `case_studies/delivery_route_risk/dashboard.html`。若线路结果发生变化，需同步更新 HTML 内嵌数据、预览图和封面。

## 分析边界

- 数据是 2016–2018 年的历史快照，不能代表 Olist 当前经营状况；
- 数据集起止日期之外的购买不可见，客户分析存在观察窗口截断；
- 没有流量、营销活动、成本与完整退款数据，不能计算转化率、活动增量或利润；
- 订单状态和时间字段存在少量冲突，项目保留审计结果而不擅自修正原始记录；
- 延迟和低评分之间是观察到的相关关系，不是因果识别结果。
