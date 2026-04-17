# 🛒 Intelligent Supply Chain Optimisation & Volatility Tracking
### UK Supermarkets — Full Data Analytics Project

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-SQLite%2FPostgreSQL-orange?logo=postgresql&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-yellow?logo=powerbi&logoColor=black)
![pandas](https://img.shields.io/badge/pandas-Data%20Engineering-150458?logo=pandas&logoColor=white)

---

## 📌 Project Overview

This project delivers an end-to-end intelligent supply chain analytics solution for UK supermarkets, covering automated data engineering, advanced SQL analysis, and an interactive Power BI dashboard with prescriptive insights.

The pipeline ingests 2,000 raw supply chain records, detects and quarantines corrupted data, engineers advanced features, and surfaces actionable business intelligence across 5 UK regions and 6 product categories.

---

## 📁 Repository Structure

```
├── phase1_pipeline.py                  # Python data engineering pipeline
├── phase2_sql.py                       # SQL analytical queries
├── uk_supermarket_supply_enriched.csv  # Cleaned & enriched dataset (output)
├── quarantined_data.csv                # Anomalous records flagged for audit
├── Supply_Chain_Analytics_Report.docx  # Full project report
└── README.md
```

---

## 🗂️ Dataset

**File:** `uk_supermarket_supply_2000.csv`  
**Records:** 2,000 rows | **Columns:** 11

| Column | Description |
|---|---|
| `Date` | Transaction date (DD/MM/YYYY) |
| `Region` | UK region (Scotland, North West, Yorkshire, West Midlands, London) |
| `Store_ID` | Unique store identifier |
| `Category` | Product category (Bakery, Dairy, Meat, Frozen, Fresh Produce, Festive) |
| `Opening_Stock` | Stock at start of day |
| `Deliveries` | Units delivered |
| `Daily_Sales` | Units sold |
| `Closing_Stock` | Stock at end of day |
| `Lead_Time_Days` | Supplier lead time in days |
| `Supplier_Status` | On-Time / Delayed / Cancelled |
| `Stock_Status` | Healthy / Warning / Critical (recalculated in pipeline) |

---

## ⚙️ Phase 1 — Python Data Engineering Pipeline

**Script:** `phase1_pipeline.py`  
**Tech:** `pandas`, `SQLAlchemy`, `numpy`

### Steps

**1. Data Ingestion & Transformation**
- Parses UK date format (`dayfirst=True`)
- Enforces numeric dtypes on all inventory columns

**2. Heuristic Anomaly Filtering**
- Flags rows where `Daily_Sales > (Opening_Stock + Deliveries)` — mathematically impossible
- **44 records quarantined** (2.2%) → exported to `quarantined_data.csv`

**3. Stock Status Recalculation**
- Overwrites unreliable legacy labels using deterministic thresholds:

| Closing Stock | Status |
|---|---|
| < 50 | Critical |
| 50 – 149 | Warning |
| ≥ 150 | Healthy |

**4. Feature Engineering**

- **Supplier Reliability Score** — custom row-wise function:
  - Base: 100 pts | +10 On-Time | -30 Delayed | -60 Cancelled | -2 per Lead_Time_Day | Floor: 0

- **Category Volatility Index** — Coefficient of Variation per category:
  - CV = (Std Dev / Mean) × 100

| Category | Volatility (CV%) |
|---|---|
| Dairy | 72.75% |
| Fresh Produce | 72.29% |
| Festive | 68.80% |
| Frozen | 67.79% |
| Bakery | 66.59% |
| Meat | 66.23% |

**5. Database Loading**
- Pushes 1,956 enriched records to SQL table `uk_supermarket_supply`

### Run

```bash
pip install pandas sqlalchemy numpy
python phase1_pipeline.py
```

---

## 🗃️ Phase 2 — SQL Analytical Queries

**Script:** `phase2_sql.py`  
**Constraint:** No CTEs (`WITH`) or Window Functions (`OVER`, `LAG`, `LEAD`)  
**Techniques:** Correlated Subqueries · Conditional Aggregation · Advanced `HAVING`

### Query 1 — Chronic Under-Delivery Detector
Identifies Store & Category combinations where:
- Total deliveries < 50% of sales volume **AND**
- Supplier failure rate (Delayed + Cancelled) > 20%

**Result:** 262 combinations flagged. Worst case: `UK-LON-66` (Fresh Produce) — 0% delivery coverage.

### Query 2 — "Perfect Storm" Vulnerability Finder
Finds dates and stores where a supplier **Cancelled** on a day with **above-regional-average sales** — peak stockout risk.

**Result:** 85 events found. `UK-WES-51` (West Midlands, Dairy) hit **zero closing stock** on 5 Nov 2025.

### Query 3 — Supplier Impact Stress Test
Calculates average closing stock per region: **On-Time vs Delayed**.  
Returns only regions where delay causes a drop > 20 units.

| Region | Avg Stock (On-Time) | Avg Stock (Delayed) | Drop |
|---|---|---|---|
| Scotland | 194.47 | 156.70 | **37.78 units** |
| Yorkshire | 190.93 | 156.78 | **34.15 units** |

### Query 4 — "False Alarm" Audit
Identifies stores labelled `Critical` by the legacy system despite `Closing_Stock ≥ 150`.

**Result:** 8 stores, 10 false alarm incidents. 5 stores had a 100% false alarm rate — confirming the need for the Phase 1 recalculation.

### Run

```bash
python phase2_sql.py
```

> Requires `phase1_pipeline.py` to have been run first to populate the database.

---

## 📊 Phase 3 — Power BI Dashboard

**File:** `Supply_Chain_Analytics_Report.docx` (full DAX & Power Query spec)

### Data Model — Star Schema

```
Dim_Date ──────┐
               ├──► Fact_Inventory
Dim_Store ─────┘
```

| Table | Type | Key |
|---|---|---|
| `Fact_Inventory` | Fact | DateKey, StoreKey |
| `Dim_Date` | Dimension | DateKey (PK) + Year, Month, Week, Quarter |
| `Dim_Store` | Dimension | StoreKey (PK) + Store_ID, Region |

### Dashboard Pages

| Page | Content |
|---|---|
| Executive Summary | KPI cards + Smart Narrative text |
| Stock Trend Hub | Time-series line chart + decomposition tree |
| Supplier Performance | Bar chart (On-Time vs Delayed) + scatter plot |
| Geographic Risk Map | UK filled map (stockout intensity by region) |
| What-If Simulator | Lead time reduction slider + lost sales recalculation |

### Key DAX Measures

- `Supplier Failure Rate %` — % of Delayed + Cancelled deliveries
- `Delivery Coverage %` — deliveries as % of sales
- `Supply Chain Narrative` — dynamic text combining stock level, failure rate, and regional context
- `KPI Color Flag` — RED only when stock is low **AND** supplier is delayed (dual condition)
- `Estimated Lost Sales (What-If)` — recalculates live when lead time slider is adjusted

---

## 📈 Key Findings Summary

| Finding | Detail |
|---|---|
| Anomaly rate | 2.2% of records were mathematically impossible and quarantined |
| Mislabelled records corrected | 98 Stock_Status labels fixed by pipeline |
| Mean supplier reliability | 86.94 / 110 overall |
| Highest risk category | Dairy (CV 72.75%) — highest demand volatility |
| Worst under-delivery store | UK-LON-66 — 0% delivery coverage |
| Perfect Storm events | 85 high-risk cancellation + high demand coincidences |
| Most delay-sensitive region | Scotland — avg stock drops 37.78 units per delayed delivery |

---

## 🛠️ Tech Stack

| Tool | Purpose |
|---|---|
| Python 3.10+ | Data engineering pipeline |
| pandas | Data transformation & feature engineering |
| SQLAlchemy | Database ORM & connection |
| SQLite / PostgreSQL | Analytical query execution |
| Power BI Desktop | Interactive dashboard |
| Power Query (M) | ETL & star schema transformation |
| DAX | Measures, KPIs, narratives, what-if analysis |

---

## 🚀 Getting Started

```bash
# 1. Clone the repo
git clone https://github.com/your-username/supply-chain-analytics.git
cd supply-chain-analytics

# 2. Install dependencies
pip install pandas sqlalchemy numpy

# 3. Run the pipeline
python phase1_pipeline.py

# 4. Run the SQL analysis
python phase2_sql.py
```

For the Power BI dashboard, open Power BI Desktop and connect to either:
- `uk_supermarket_supply_enriched.csv` (flat file), or
- The SQLite database file `supply_chain.db` generated by the pipeline

Then follow the star schema and DAX specifications in `Supply_Chain_Analytics_Report.docx`.

---

## 📄 License

This project was completed as part of a data analytics placement programme.  
All data is synthetic and for educational purposes only.
