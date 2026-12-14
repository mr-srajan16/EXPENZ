# EXPENZ — Database Setup & Application User Guide

---

## Part A: Oracle SQL Database Setup Guide

### Step 1: Create Oracle User & Privileges (Oracle XE / 19c / 21c)
Connect as `SYSDBA` in SQL*Plus or Oracle SQL Developer:
```sql
ALTER SESSION SET CONTAINER = XEPDB1;
CREATE USER expenz_user IDENTIFIED BY "StrongPassword123";
GRANT CONNECT, RESOURCE, CREATE VIEW TO expenz_user;
ALTER USER expenz_user QUOTA UNLIMITED ON USERS;
```

### Step 2: Run Schema & Power BI Views
Connect as `expenz_user`:
```sql
@database/schema.sql
@powerbi/sql_views.sql
```
Optional sample seed script:
```sql
@database/seed_data.sql
```

### Step 3: Configure `.env`
```ini
EXPENZ_DB_BACKEND=oracle
ORACLE_HOST=localhost
ORACLE_PORT=1521
ORACLE_SERVICE_NAME=XEPDB1
ORACLE_USER=expenz_user
ORACLE_PASSWORD=StrongPassword123
ORACLE_DSN=localhost:1521/XEPDB1
```
EXPENZ uses `python-oracledb` in **thin mode**, so no separate Oracle Instant Client installation is needed for Python connectivity.

### Step 4: Local SQLite Development Adapter (Optional Dev Mode)
When presenting or developing on a machine without Oracle Server installed:
- Either set `EXPENZ_DB_BACKEND=sqlite` in `.env`, OR
- Start `streamlit run app.py` and click **Use Local SQLite Development Adapter** when prompted.

---

## Part B: Application User Guide

### 1. Signing In or Launching Demo Mode
- **Create Account**: Register with a unique username, email, monthly income goal (`₹`), and password (`>= 8` characters). Your account automatically receives 13 Expense categories and 5 Income categories.
- **Launch Demo Mode (1-Click)**: Creates/opens the `srajan_demo` user pre-loaded with 4 months of realistic INR transactions, budgets, alerts, savings goals, and recurring rules.

### 2. Dashboard Overview
- Inspect 8 live KPIs, switch month/year scope, monitor active budget alerts (`50%`, `75%`, `90%`, `100%+`), and review Income vs Expense, Spending Trend, Category Breakdown, and Recent Transactions.

### 3. Transactions & Categories
- Use **💳 Transactions** to add, search, filter (date range, category, payment method, type), edit, or safely delete entries (confirmation checkbox required).
- Use **🏷️ Categories** to add custom categories with icons & colors, edit existing ones, or delete unused categories.

### 4. Budgets, Savings Goals & Recurring Transactions
- **🎯 Budgets**: Set an Overall Monthly Budget and per-category caps. Warnings appear automatically on both the Budgets page and Dashboard.
- **🏦 Savings Goals**: Create goals (e.g., *New Laptop*, *Emergency Fund*), add contributions with 1 click, and track Pending vs Completed status.
- **🔁 Recurring**: Configure Daily, Weekly, Monthly, or Yearly rules. EXPENZ automatically checks due dates on login and prevents duplicate entries using both application checks and a unique `(RECURRING_ID, TX_DATE)` database index.

### 5. Analytics, Insights, Calendar, Import/Export & Power BI
- **📈 Analytics**: Analyze custom date ranges, Weekday vs Weekend spending, Highest/Lowest months, Yearly comparison, and your composite **Financial Health Score (0–100)**.
- **💡 Insights**: View factual MoM spending shifts and saving recommendations computed directly from your database.
- **📅 Financial Calendar**: Inspect daily cash inflows (`+₹`) and outflows (`-₹`) in a monthly grid.
- **📤 Import & Export**: Download the CSV template, bulk import CSV/Excel statements with duplicate checks, or download Transaction CSV, Styled Excel (`.xlsx`), Category CSV, Monthly PDF, and Yearly PDF reports.
- **📊 Power BI Hub**: Preview all 5 SQL views and export CSV datasets ready for Power BI Desktop.
