# EXPENZ — Academic Project Viva Questions & Answers

### 1. What is EXPENZ and what problem does it solve?
**Answer:** EXPENZ is a full-stack Personal Finance & Expense Management System built with Python, Streamlit, Oracle SQL, Pandas, NumPy, Plotly, ReportLab, and Power BI. It solves the fragmentation of manual expense tracking by centralizing multi-user transaction management, automated budget threshold alerting, savings goal tracking, recurring transaction scheduling, real-data insights, PDF/Excel reporting, and BI analytics in one application.

### 2. Why did you choose Oracle SQL as the primary database?
**Answer:** Oracle SQL offers enterprise-grade relational integrity, strong ACID compliance, identity columns, function-based unique indexes (such as enforcing unique overall/category budgets and preventing duplicate recurring transactions), analytical SQL views, and native integration with Microsoft Power BI.

### 3. How did you handle database connectivity if Oracle is unavailable locally?
**Answer:** `database/connection.py` keeps Oracle SQL (`python-oracledb` thin mode) as the primary configured backend (`EXPENZ_DB_BACKEND=oracle`) and provides an explicit SQLite development adapter (`database/sqlite_schema.sql`) mirroring the same 6 tables, constraints, and 5 analytical views. The UI explicitly shows which backend is active and never silently replaces Oracle.

### 4. How is user data isolated and how are passwords secured?
**Answer:** Passwords are never stored in plain text; they are salted and hashed using `bcrypt` (`rounds=12`) in `modules/authentication.py`. Every data table includes a `USER_ID` foreign key referencing `USERS(USER_ID)`, and every parameterized SQL query filters explicitly by `:user_id` so users can never view or modify another user's records.

### 5. How do you prevent SQL Injection?
**Answer:** All database reads and writes in `database/queries.py` and `modules/` use **named bind parameters** (`:user_id`, `:amount`, `:tx_date`, etc.) passed separately to the database driver (`oracledb` / `sqlite3`), rather than string concatenation.

### 6. Explain your database normalization (3NF).
**Answer:**
- **1NF:** All columns hold atomic values (`AMOUNT`, `TX_DATE`, `CATEGORY_NAME`, etc.).
- **2NF:** Every non-key attribute depends fully on its single-column surrogate primary key (`USER_ID`, `CATEGORY_ID`, `TRANSACTION_ID`, `BUDGET_ID`, `GOAL_ID`, `RECURRING_ID`).
- **3NF:** Category metadata (`CATEGORY_NAME`, `ICON`, `COLOR`) is stored in `CATEGORIES` rather than repeated in `TRANSACTIONS`, and user metadata lives solely in `USERS`, eliminating transitive dependencies.

### 7. How do you prevent duplicate recurring transactions?
**Answer:** Two layers of protection are used: (1) `process_due_recurring_transactions()` checks `TRANSACTIONS` for an existing record matching `(USER_ID, RECURRING_ID, TX_DATE)` before inserting, and (2) the database schema enforces a unique index `UQ_TX_RECURRING_DATE` on `(RECURRING_ID, TX_DATE)` whenever `RECURRING_ID` is not null.

### 8. How does the Budget Alert Engine work?
**Answer:** `modules/budgets.py` aggregates actual `Expense` transactions for the selected month and year, computes `utilization_pct = (actual_spent / budget_amount) * 100`, and classifies alerts across 4 thresholds: `>= 50%` (Normal Notification), `>= 75%` (Warning), `>= 90%` (Critical Warning), and `>= 100%` (Budget Exceeded).

### 9. How are Financial Insights and the Financial Health Score calculated?
**Answer:** All insights in `modules/insights.py` are computed deterministically from real database rows using Pandas and NumPy—comparing month-over-month category totals (`>= 15%` shifts), top category share, savings rate, and weekday vs weekend spending ratios. The Financial Health Score (0–100) combines savings rate (50 pts), monthly expense stability via coefficient of variation (30 pts), and budget adherence (20 pts).

### 10. How does EXPENZ integrate with Microsoft Power BI?
**Answer:** Five normalized analytical views (`VW_TRANSACTIONS_DETAIL`, `VW_MONTHLY_SUMMARY`, `VW_CATEGORY_EXPENSES`, `VW_BUDGET_UTILIZATION`, `VW_SAVINGS_GOALS_PROGRESS`) are defined in `powerbi/sql_views.sql` alongside DAX measures in `powerbi/dax_measures.md`. Power BI Desktop can either connect directly to Oracle SQL or load live exported datasets from `powerbi/export_datasets.py`.
