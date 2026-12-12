# Olist e-commerce analytics

[中文](README.md) · [Interactive dashboard](https://zzysgqt.github.io/olist-ecommerce-analytics/) · [Route data](case_studies/delivery_route_risk/data/route_priority.csv) · [SQL queries](sql/)

![Late delivery rates for SP to RJ, the 70-route sample and SP to SP](docs/cover.svg)

**Which delivery route should the operations team investigate first?** São Paulo to Rio de Janeiro (SP → RJ) stands out. Of 8,048 orders, 1,258 arrived late. Its late delivery rate of **15.63%** was nearly twice the pooled rate across 70 routes. Late orders on this route arrived almost 13 days behind schedule on average.

Within São Paulo (SP → SP), 1,907 deliveries arrived late, the highest count in the sample. With 30,313 orders and a 6.29% late rate, this route warrants volume monitoring. For SP → RJ, I would first break down delays by month and seller to see whether the pattern is persistent or concentrated.

[![Explore the 70 routes in the interactive dashboard](case_studies/delivery_route_risk/figures/dashboard_preview.png)](https://zzysgqt.github.io/olist-ecommerce-analytics/)

The dashboard and detailed reports are in Chinese. The [standalone HTML](case_studies/delivery_route_risk/dashboard.html) also works offline after download.

## Findings

| Question | Evidence | Query |
| --- | --- | --- |
| When did purchases peak? | November 2017 saw 7,289 delivered orders, up 62.77% month over month. Customer payments peaked that month even though average payment per order peaked in April. | [Monthly KPIs](sql/12_monthly_kpi.sql) |
| How many customers returned? | 2,801 of 93,358 customers placed at least two delivered orders (3.00%). Same-day purchases may include split orders. | [Repeat purchases](sql/15_customer_repeat_summary.sql) |
| How concentrated were sales? | The top 127 sellers accounted for half of product sales. The largest seller contributed 1.72%. | [Seller concentration](sql/23_seller_concentration.sql) |
| How did reviews differ? | Among reviewed orders, 53.99% of late orders and 9.19% of on-time orders averaged at most two stars. The association persisted across order structures. | [Review analysis](sql/24_delivery_review_relationship.sql) · [Stratification](sql/25_delivery_review_structure_control.sql) |

![Business overview](outputs/figures/olist_business_dashboard.png)

## Scope and method

- I loaded nine CSV files into SQLite and aggregated items, payments and reviews separately by order before joining them. This prevents multiple payments and items from multiplying sales totals.
- Customer counts use `customer_unique_id`. Monthly comparisons cover February 2017 through July 2018 to avoid partial months.
- Of 99,441 orders, 96,470 were delivered with both dates available. Of these, 7,826 arrived after the estimated delivery date (8.11%).
- The [route analysis](case_studies/delivery_route_risk/code/route_priority.sql) excludes 1,275 multi-seller orders and 5,126 orders on routes with fewer than 100 orders. That leaves 7,345 late deliveries out of 90,069 (8.15%).
- These historical observations cannot establish why shipments were late or whether delays caused poor reviews. The data also lacks the costs needed to estimate profit.

## Reproduce the analysis

Use Python 3.11. From the repository root, run the following in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Extract the nine [Olist CSV files](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) into `data/raw/`. Run the main analysis and the route case separately.

```powershell
python scripts/build_database.py
python scripts/validate_project.py
python scripts/create_portfolio_dashboard.py
cd case_studies/delivery_route_risk
python code/run_route_priority.py
python code/make_figures.py
```

## Tests and publication

From the repository root, run `python -m unittest discover -s tests -v` without downloading the dataset. Tests exercise the route query against synthetic orders and compare the published metrics with the committed CSVs.

[GitHub Actions](https://github.com/zzysgqt/olist-ecommerce-analytics/actions/workflows/portfolio.yml) runs these checks on pull requests and pushes to main. After a successful main build, Pages publishes the committed dashboard HTML. If the route results change, update the embedded data and static previews before publishing.
