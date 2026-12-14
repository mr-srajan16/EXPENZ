# EXPENZ — Microsoft Power BI Integration Guide

## 1. Overview
EXPENZ is architected with dedicated Oracle SQL analytical views (`powerbi/sql_views.sql`) so Microsoft Power BI Desktop can connect directly to the live Oracle database or consume synchronized analytical dataset exports generated from the live database (`powerbi/export_datasets.py`).

---

## 2. Analytical Datasets Provided

| Dataset Name | Source View | Purpose |
|---|---|---|
| Transaction Dataset | `VW_TRANSACTIONS_DETAIL` | Granular transaction-level fact table with category, day type, and payment mode |
| Monthly Summary Dataset | `VW_MONTHLY_SUMMARY` | Monthly income, expense, net savings, and savings rate |
| Category Expense Dataset | `VW_CATEGORY_EXPENSES` | Category-wise monthly spend totals, counts, and averages |
| Budget Utilization Dataset | `VW_BUDGET_UTILIZATION` | Monthly & category budget limits vs actual spend and alert status |
| Savings Dataset | `VW_SAVINGS_GOALS_PROGRESS` | Savings targets, saved amounts, completion %, and goal status |

---

## 3. Option A: Direct Connection to Oracle SQL (Recommended)

1. Ensure Oracle Database schema and views are installed:
   ```sql
   @database/schema.sql
   @powerbi/sql_views.sql
   ```
2. Install **Oracle Data Provider for .NET (ODP.NET)** or Oracle Client (64-bit) matching Power BI Desktop (64-bit).
3. Open **Power BI Desktop** -> **Get Data** -> **Database** -> **Oracle database**.
4. Enter Server as `localhost:1521/XEPDB1` (or your configured `ORACLE_DSN`), choose **Import** or **DirectQuery**, and sign in with your `ORACLE_USER` / `ORACLE_PASSWORD`.
5. In the Navigator, select the 5 views:
   - `VW_TRANSACTIONS_DETAIL`
   - `VW_MONTHLY_SUMMARY`
   - `VW_CATEGORY_EXPENSES`
   - `VW_BUDGET_UTILIZATION`
   - `VW_SAVINGS_GOALS_PROGRESS`
6. Click **Load**.

---

## 4. Option B: Live Synchronized Dataset Export (When Oracle ODBC/ODP.NET is Unavailable)

1. Inside the EXPENZ Streamlit app, navigate to **📊 Power BI Hub**.
2. Click **Export All 5 Power BI Datasets (CSV)** (writes live database records to `exports/powerbi/`).
3. In **Power BI Desktop**, go to **Get Data** -> **Text/CSV** and load each of the 5 CSV files from `exports/powerbi/`.
4. Whenever new transactions are added in EXPENZ, re-export and click **Refresh** in Power BI Desktop.

---

## 5. Data Model & Relationships

1. Create a **DateTable** in Power BI Modeling -> New Table:
   ```dax
   DateTable = CALENDAR(MIN(VW_TRANSACTIONS_DETAIL[TX_DATE]), MAX(VW_TRANSACTIONS_DETAIL[TX_DATE]))
   ```
2. Link `DateTable[Date]` (`1`) -> `VW_TRANSACTIONS_DETAIL[TX_DATE]` (`*`).
3. Create the DAX measures from `powerbi/dax_measures.md`.
4. Add a global **USER_ID** or **USERNAME** slicer so each user's analytics stay isolated.

---

## 6. Recommended 5-Page Power BI Dashboard Layout

1. **Page 1 — Financial Overview**: KPI Cards (`Total Income`, `Total Expenses`, `Net Balance`, `Savings Rate %`), Donut chart of Income vs Expense, Top Transactions table.
2. **Page 2 — Monthly Trends**: Clustered Column Chart (`YEAR_MONTH` vs `TOTAL_INCOME` & `TOTAL_EXPENSE`), Area chart of `NET_SAVINGS`, MoM Expense Change KPI.
3. **Page 3 — Expense Categories**: Treemap & Horizontal Bar of `CATEGORY_NAME` by `TOTAL_SPENT`, Payment Method Donut, Weekday vs Weekend Column Chart (`DAY_TYPE`).
4. **Page 4 — Budget Analysis**: Gauge / Bullet Visuals of `Budget Utilization %`, Conditional-formatted Matrix showing `BUDGET_SCOPE`, `BUDGET_AMOUNT`, `ACTUAL_SPENT`, `REMAINING_AMOUNT`, and `ALERT_STATUS`.
5. **Page 5 — Savings Analysis**: Progress Bar Chart of `GOAL_NAME` (`SAVED_AMOUNT` vs `TARGET_AMOUNT`), Cards for `Completed Goals Count` and `Pending Goals Count`, Target Date timeline.
