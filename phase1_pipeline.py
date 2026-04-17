"""
=============================================================================
Phase 1: Python Data Engineering & Programmatic Analysis
Project: Intelligent Supply Chain Optimisation & Volatility Tracking
         for UK Supermarkets
=============================================================================
"""

import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
import warnings
warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────────────────────────────────────
# STEP 1: Robust Data Ingestion & Transformation
# ─────────────────────────────────────────────────────────────────────────────
print("=" * 70)
print("STEP 1: Data Ingestion & Transformation")
print("=" * 70)

df = pd.read_csv("/mnt/user-data/uploads/uk_supermarket_supply_2000.csv")

# Standardise date format (dayfirst=True for UK DD/MM/YYYY format)
df["Date"] = pd.to_datetime(df["Date"], dayfirst=True)

# Enforce numeric types for all inventory metrics
numeric_cols = ["Opening_Stock", "Deliveries", "Daily_Sales",
                "Closing_Stock", "Lead_Time_Days"]
for col in numeric_cols:
    df[col] = pd.to_numeric(df[col], errors="coerce")

print(f"  ✓ Loaded {len(df):,} rows, {df.shape[1]} columns")
print(f"  ✓ Date range: {df['Date'].min().date()} → {df['Date'].max().date()}")
print(f"  ✓ Dtypes enforced: {numeric_cols}")
print()

# ─────────────────────────────────────────────────────────────────────────────
# STEP 2: Heuristic Anomaly Filtering ("The Intelligent Filter")
# ─────────────────────────────────────────────────────────────────────────────
print("=" * 70)
print("STEP 2: Heuristic Anomaly Filtering")
print("=" * 70)

# Flag mathematically impossible rows: Daily_Sales > (Opening_Stock + Deliveries)
anomaly_mask = df["Daily_Sales"] > (df["Opening_Stock"] + df["Deliveries"])
quarantined_df = df[anomaly_mask].copy()
clean_df = df[~anomaly_mask].copy().reset_index(drop=True)

print(f"  ✓ Total records      : {len(df):,}")
print(f"  ✓ Anomalous records  : {len(quarantined_df):,}  "
      f"({len(quarantined_df)/len(df)*100:.1f}%)")
print(f"  ✓ Clean records      : {len(clean_df):,}")

quarantined_df.to_csv("/mnt/user-data/outputs/quarantined_data.csv", index=False)
print("  ✓ Quarantined records saved → quarantined_data.csv")
print()

# ─────────────────────────────────────────────────────────────────────────────
# STEP 3: Standardisation & Status Recalculation
# ─────────────────────────────────────────────────────────────────────────────
print("=" * 70)
print("STEP 3: Stock Status Recalculation")
print("=" * 70)

# Show the before picture
print("  Before correction:")
print(f"    {clean_df['Stock_Status'].value_counts().to_dict()}")

def recalculate_stock_status(closing_stock: float) -> str:
    """Applies deterministic inventory thresholds to derive true stock status."""
    if closing_stock < 50:
        return "Critical"
    elif closing_stock < 150:
        return "Warning"
    else:
        return "Healthy"

# Overwrite all labels – no reliance on original (potentially erroneous) values
clean_df["Stock_Status"] = clean_df["Closing_Stock"].apply(recalculate_stock_status)

# Count mislabelled rows that were corrected
print("  After correction:")
print(f"    {clean_df['Stock_Status'].value_counts().to_dict()}")
print()

# ─────────────────────────────────────────────────────────────────────────────
# STEP 4A: Supplier Reliability Scoring
# ─────────────────────────────────────────────────────────────────────────────
print("=" * 70)
print("STEP 4A: Supplier Reliability Scoring")
print("=" * 70)

def supplier_reliability_score(row) -> float:
    """
    Custom scoring function per row.
    Base: 100
      +10 for On-Time delivery
      -30 for Delayed delivery
      -60 for Cancelled delivery
      -2  per Lead_Time_Day
    Floor: 0 (score cannot go negative)
    """
    score = 100.0
    status = str(row["Supplier_Status"]).strip()
    if status == "On-Time":
        score += 10
    elif status == "Delayed":
        score -= 30
    elif status == "Cancelled":
        score -= 60
    score -= 2 * row["Lead_Time_Days"]
    return max(0.0, score)

clean_df["Supplier_Reliability_Score"] = clean_df.apply(
    supplier_reliability_score, axis=1
)

print(f"  ✓ Score range  : {clean_df['Supplier_Reliability_Score'].min():.1f} "
      f"– {clean_df['Supplier_Reliability_Score'].max():.1f}")
print(f"  ✓ Mean score   : {clean_df['Supplier_Reliability_Score'].mean():.2f}")
print(f"  Breakdown by Supplier_Status:")
print(clean_df.groupby("Supplier_Status")["Supplier_Reliability_Score"]
      .mean().round(2).to_string(header=False))
print()

# ─────────────────────────────────────────────────────────────────────────────
# STEP 4B: Demand Volatility Profiling (Category Volatility Index)
# ─────────────────────────────────────────────────────────────────────────────
print("=" * 70)
print("STEP 4B: Demand Volatility Profiling")
print("=" * 70)

# Coefficient of Variation (CV) = (StdDev / Mean) * 100 per Category
cv_by_category = (
    clean_df.groupby("Category")["Daily_Sales"]
    .agg(["std", "mean"])
    .assign(CV=lambda x: (x["std"] / x["mean"]) * 100)
    ["CV"]
    .round(4)
)

# Map back to main dataframe as Category_Volatility_Index
clean_df["Category_Volatility_Index"] = clean_df["Category"].map(cv_by_category)

print("  Category Volatility Index (CV of Daily_Sales):")
for cat, cv in cv_by_category.sort_values(ascending=False).items():
    bar = "█" * int(cv / 3)
    print(f"    {cat:<15} CV = {cv:6.2f}%  {bar}")
print()

# ─────────────────────────────────────────────────────────────────────────────
# STEP 5: Database Loading (SQLite as portable stand-in for PostgreSQL/SQL Server)
# ─────────────────────────────────────────────────────────────────────────────
print("=" * 70)
print("STEP 5: Database Loading")
print("=" * 70)

DB_PATH = "/home/claude/supply_chain.db"
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)

clean_df.to_sql(
    name="uk_supermarket_supply",
    con=engine,
    if_exists="replace",
    index=False
)

with engine.connect() as conn:
    row_count = conn.execute(
        text("SELECT COUNT(*) FROM uk_supermarket_supply")
    ).scalar()

print(f"  ✓ Table 'uk_supermarket_supply' loaded with {row_count:,} rows")
print(f"  ✓ Columns: {list(clean_df.columns)}")
print()

# ─────────────────────────────────────────────────────────────────────────────
# Export enriched dataset for downstream use (Power BI / reports)
# ─────────────────────────────────────────────────────────────────────────────
clean_df.to_csv("/mnt/user-data/outputs/uk_supermarket_supply_enriched.csv", index=False)
print("  ✓ Enriched dataset saved → uk_supermarket_supply_enriched.csv")
print()
print("=" * 70)
print("PHASE 1 COMPLETE")
print("=" * 70)
