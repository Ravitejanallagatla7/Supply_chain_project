"""
=============================================================================
Phase 2: SQL Advanced Analytical Processing
Constraint: No CTEs (WITH) or Window Functions (OVER, LAG, LEAD).
            Uses Correlated Subqueries, Conditional Aggregation, HAVING.
=============================================================================
"""

from sqlalchemy import create_engine, text
import pandas as pd

DB_PATH = "/home/claude/supply_chain.db"
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)

def run_query(title: str, sql: str) -> pd.DataFrame:
    with engine.connect() as conn:
        df = pd.read_sql(text(sql), conn)
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")
    print(df.to_string(index=False))
    print(f"\n  → {len(df)} row(s) returned")
    return df


# ─────────────────────────────────────────────────────────────────────────────
# QUERY 1: The "Chronic Under-Delivery" Detector
# ─────────────────────────────────────────────────────────────────────────────
# Find Store & Category combinations where:
#   - Total deliveries < 50% of total sales volume  (supply gap)
#   - AND supplier failure rate (Delayed + Cancelled) > 20%
#
# Technique: Multi-condition HAVING clause with nested SUM(CASE ...)
# ─────────────────────────────────────────────────────────────────────────────
sql_q1 = """
SELECT
    Store_ID,
    Category,
    SUM(Deliveries)                                                 AS Total_Deliveries,
    SUM(Daily_Sales)                                                AS Total_Sales,
    ROUND(CAST(SUM(Deliveries) AS FLOAT) / SUM(Daily_Sales) * 100, 2)
                                                                    AS Delivery_Coverage_Pct,
    COUNT(*)                                                        AS Total_Rows,
    SUM(CASE WHEN Supplier_Status IN ('Delayed','Cancelled') THEN 1 ELSE 0 END)
                                                                    AS Failure_Count,
    ROUND(
        CAST(SUM(CASE WHEN Supplier_Status IN ('Delayed','Cancelled') THEN 1 ELSE 0 END) AS FLOAT)
        / COUNT(*) * 100
    , 2)                                                            AS Failure_Rate_Pct
FROM uk_supermarket_supply
GROUP BY Store_ID, Category
HAVING
    -- Deliveries cover less than 50% of sales
    CAST(SUM(Deliveries) AS FLOAT) / SUM(Daily_Sales) < 0.50
    -- AND supplier failure rate exceeds 20%
    AND CAST(
        SUM(CASE WHEN Supplier_Status IN ('Delayed','Cancelled') THEN 1 ELSE 0 END) AS FLOAT
    ) / COUNT(*) > 0.20
ORDER BY Delivery_Coverage_Pct ASC
"""
df_q1 = run_query(
    "QUERY 1 — Chronic Under-Delivery Detector",
    sql_q1
)


# ─────────────────────────────────────────────────────────────────────────────
# QUERY 2: The "Perfect Storm" Vulnerability Finder
# ─────────────────────────────────────────────────────────────────────────────
# Find dates & stores where:
#   - A supplier Cancelled their delivery
#   - AND that store's Daily_Sales exceeded the overall regional average
#
# Technique: Correlated Subquery inside WHERE clause to calculate regional
#            averages dynamically, row-by-row.
# ─────────────────────────────────────────────────────────────────────────────
sql_q2 = """
SELECT
    s.Date,
    s.Store_ID,
    s.Region,
    s.Category,
    s.Daily_Sales,
    s.Closing_Stock,
    ROUND(
        (SELECT AVG(s2.Daily_Sales)
         FROM   uk_supermarket_supply s2
         WHERE  s2.Region = s.Region),
    2) AS Regional_Avg_Sales
FROM uk_supermarket_supply s
WHERE
    s.Supplier_Status = 'Cancelled'
    AND s.Daily_Sales > (
        SELECT AVG(s2.Daily_Sales)
        FROM   uk_supermarket_supply s2
        WHERE  s2.Region = s.Region
    )
ORDER BY s.Region, s.Date, s.Daily_Sales DESC
"""
df_q2 = run_query(
    "QUERY 2 — 'Perfect Storm' Vulnerability Finder",
    sql_q2
)


# ─────────────────────────────────────────────────────────────────────────────
# QUERY 3: Supplier Impact Stress Test
# ─────────────────────────────────────────────────────────────────────────────
# Compare average closing stock per Region when On-Time vs Delayed.
# Return only regions where delay causes avg stock to DROP by > 20 units.
#
# Technique: Cross-conditional aggregation (pivot) in SELECT + HAVING.
# ─────────────────────────────────────────────────────────────────────────────
sql_q3 = """
SELECT
    Region,
    ROUND(AVG(CASE WHEN Supplier_Status = 'On-Time'  THEN Closing_Stock END), 2)
                                                   AS Avg_Stock_OnTime,
    ROUND(AVG(CASE WHEN Supplier_Status = 'Delayed'  THEN Closing_Stock END), 2)
                                                   AS Avg_Stock_Delayed,
    ROUND(
        AVG(CASE WHEN Supplier_Status = 'On-Time' THEN Closing_Stock END) -
        AVG(CASE WHEN Supplier_Status = 'Delayed' THEN Closing_Stock END)
    , 2)                                           AS Stock_Drop_On_Delay
FROM uk_supermarket_supply
GROUP BY Region
HAVING
    AVG(CASE WHEN Supplier_Status = 'On-Time' THEN Closing_Stock END) IS NOT NULL
    AND AVG(CASE WHEN Supplier_Status = 'Delayed' THEN Closing_Stock END) IS NOT NULL
    AND (
        AVG(CASE WHEN Supplier_Status = 'On-Time' THEN Closing_Stock END) -
        AVG(CASE WHEN Supplier_Status = 'Delayed' THEN Closing_Stock END)
    ) > 20
ORDER BY Stock_Drop_On_Delay DESC
"""
df_q3 = run_query(
    "QUERY 3 — Supplier Impact Stress Test",
    sql_q3
)


# ─────────────────────────────────────────────────────────────────────────────
# QUERY 4: The "False Alarm" Audit
# ─────────────────────────────────────────────────────────────────────────────
# Find stores labelled 'Critical' but with Closing_Stock >= 150.
# Return each store's count of false alarms and the % of their Critical
# labels that were unjustified.
#
# Technique: Advanced set comparison mixing COUNT() with conditional SUM().
# ─────────────────────────────────────────────────────────────────────────────
sql_q4 = """
SELECT
    Store_ID,
    Region,
    COUNT(*)                                                         AS Total_Critical_Labels,
    SUM(CASE WHEN Stock_Status = 'Critical' AND Closing_Stock >= 150 THEN 1 ELSE 0 END)
                                                                     AS False_Alarm_Count,
    ROUND(
        CAST(
            SUM(CASE WHEN Stock_Status = 'Critical' AND Closing_Stock >= 150 THEN 1 ELSE 0 END)
            AS FLOAT
        ) / COUNT(*) * 100
    , 2)                                                             AS False_Alarm_Pct
FROM uk_supermarket_supply
WHERE Stock_Status = 'Critical'
GROUP BY Store_ID, Region
HAVING
    SUM(CASE WHEN Stock_Status = 'Critical' AND Closing_Stock >= 150 THEN 1 ELSE 0 END) > 0
ORDER BY False_Alarm_Pct DESC
"""
df_q4 = run_query(
    "QUERY 4 — 'False Alarm' Audit",
    sql_q4
)

print("\n" + "=" * 70)
print("  PHASE 2 COMPLETE")
print("=" * 70)
