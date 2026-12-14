# EXPENZ: Smart Personal Finance & Expense Management System
## Academic Project Report (B.Tech 2nd Year — Data Analytics)

---

## 1. Project Introduction
Personal financial literacy and disciplined expense tracking are essential skills for students and working professionals. **EXPENZ** is a full-stack Smart Personal Finance & Expense Management System engineered to transform raw daily income and expense records into actionable financial intelligence. Built using **Python, Streamlit, Oracle SQL, Pandas, NumPy, Plotly, ReportLab, OpenPyXL, and Microsoft Power BI**, EXPENZ delivers commercial-grade personal wealth tracking, budget governance, savings goal management, recurring transaction automation, and interactive BI reporting.

---

## 2. Problem Statement
Most individuals rely on fragmented bank SMS messages, spreadsheets, or memory to track spending in Indian Rupees (`₹`). Existing basic trackers suffer from several limitations:
1. Lack of multi-user data isolation and secure credential storage.
2. No proactive budget threshold alerts before overspending occurs.
3. Absence of real-time analytical indicators (month-over-month expense delta, weekday vs weekend patterns, savings rate, and financial health score).
4. Manual, error-prone recurring entry creation and lack of duplicate-safe bulk import/export pipelines.
5. Disconnection between transactional databases and Business Intelligence tools like Microsoft Power BI.

---

## 3. Objectives
- Design a **3NF normalized Oracle SQL database** with primary keys, foreign keys, check constraints, indexes, and analytical SQL views.
- Implement **secure multi-user authentication** using `bcrypt` password hashing and strict user-level data isolation.
- Build a **commercial-grade Streamlit UI** with Light/Dark themes, custom fintech CSS, and 8 real-time dashboard KPIs.
- Provide full CRUD modules for **Transactions, Categories, Monthly/Category Budgets, Savings Goals, and Recurring Transactions**.
- Compute **deterministic financial insights** and a composite **Financial Health Score** using Pandas and NumPy.
- Enable validated **CSV/Excel import** (with duplicate prevention) and **CSV, styled Excel, Monthly PDF, and Yearly PDF** exports.
- Integrate **Microsoft Power BI** using live analytical SQL views and documented DAX measures.

---

## 4. Existing System
Traditional approaches include paper ledgers, generic Excel templates, or single-device mobile notes:
- **Limitations**: Zero relational integrity, manual formula breakage, no automated recurring rules, no PDF/BI reporting pipeline, and poor historical trend visibility.

---

## 5. Proposed System
EXPENZ introduces a modular, database-driven personal finance architecture:
- **Centralized Relational Storage**: Oracle SQL (`database/schema.sql`) with an explicit SQLite development adapter (`database/sqlite_schema.sql`) when Oracle Server is offline.
- **Automated Calculations**: Zero hardcoded numbers; every KPI, alert, chart, and insight updates immediately when database rows change.
- **Proactive Governance**: Automatic budget alerts at `50%`, `75%`, `90%`, and `100%` utilization displayed on the dashboard and notification center.
- **BI-Ready Pipeline**: Dedicated SQL views (`powerbi/sql_views.sql`) and DAX measures (`powerbi/dax_measures.md`) powering a 5-page Power BI executive dashboard.

---

## 6. Technologies Used

| Layer | Technology | Purpose |
|---|---|---|
| Frontend UI | Streamlit + Custom CSS | Interactive fintech web UI, Light/Dark modes |
| Backend Logic | Python 3.11 | Modular business logic and validations |
| Primary Database | Oracle SQL (`python-oracledb`) | Normalized 3NF storage, constraints, views |
| Dev DB Adapter | SQLite (`sqlite3`) | Local development/testing when Oracle is unavailable |
| Data Processing | Pandas & NumPy | Aggregations, MoM deltas, health scoring |
| Visualization | Plotly | Interactive bar, line/area, and donut charts |
| Reporting | ReportLab & OpenPyXL | Branded PDF reports & formatted Excel workbooks |
| Security | `bcrypt` & Parameterized SQL | Password hashing & SQL injection prevention |
| BI Analytics | Microsoft Power BI + DAX | Enterprise 5-page analytical dashboards |
| Testing | `pytest` & `AppTest` | Unit, integration, and end-to-end UI verification |

---

## 7. System Architecture

```mermaid
flowchart TD
    U["User Browser (Streamlit UI)"] --> AUTH["Authentication & Session Guard"]
    AUTH --> MOD["Application Modules (Transactions, Budgets, Savings, Recurring, Analytics, Insights, Reports)"]
    MOD --> PROC["Data Processing Layer (Pandas & NumPy)"]
    MOD --> DB["Database Connectivity Layer (Parameterized SQL)"]
    DB --> ORA[("Oracle SQL Primary DB")]
    DB -. "Explicit Dev Adapter" .-> SQLITE[("SQLite Dev DB")]
    ORA --> PBI["Power BI Analytical Views & DAX"]
    MOD --> EXP["Exports (CSV, Styled Excel, Monthly/Yearly PDF)"]
```

---

## 8. Database Design
The normalized schema (`database/schema.sql`) comprises 6 core tables:
1. `USERS`: Account credentials (`PASSWORD_HASH`), income goal, theme preference.
2. `CATEGORIES`: User-scoped Expense and Income categories with icon and hex color.
3. `RECURRING_TRANSACTIONS`: Scheduled Daily/Weekly/Monthly/Yearly templates with `NEXT_DUE_DATE` and `LAST_GENERATED_DATE`.
4. `TRANSACTIONS`: Financial ledger linked to `USERS`, `CATEGORIES`, and optionally `RECURRING_TRANSACTIONS` (protected by `UQ_TX_RECURRING_DATE`).
5. `BUDGETS`: Monthly overall (`CATEGORY_ID IS NULL`) and category-specific limits enforced by `UQ_BUDGET_USER_CAT_MY`.
6. `SAVINGS_GOALS`: Target amounts, saved amounts, deadlines, priority, and status (`Pending` / `Completed`).

---

## 9. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    USERS ||--o{ CATEGORIES : owns
    USERS ||--o{ TRANSACTIONS : records
    USERS ||--o{ BUDGETS : defines
    USERS ||--o{ SAVINGS_GOALS : tracks
    USERS ||--o{ RECURRING_TRANSACTIONS : schedules
    CATEGORIES ||--o{ TRANSACTIONS : classifies
    CATEGORIES ||--o{ BUDGETS : scopes
    CATEGORIES ||--o{ RECURRING_TRANSACTIONS : categorizes
    RECURRING_TRANSACTIONS ||--o{ TRANSACTIONS : generates

    USERS {
        number USER_ID PK
        varchar USERNAME UK
        varchar FULL_NAME
        varchar EMAIL UK
        varchar PASSWORD_HASH
        number MONTHLY_INCOME_GOAL
        varchar PREFERRED_THEME
    }
    CATEGORIES {
        number CATEGORY_ID PK
        number USER_ID FK
        varchar CATEGORY_NAME
        varchar CATEGORY_TYPE
        varchar ICON
        varchar COLOR
    }
    TRANSACTIONS {
        number TRANSACTION_ID PK
        number USER_ID FK
        number CATEGORY_ID FK
        number RECURRING_ID FK
        number AMOUNT
        varchar TX_TYPE
        date TX_DATE
        varchar PAYMENT_METHOD
        varchar DESCRIPTION
    }
    BUDGETS {
        number BUDGET_ID PK
        number USER_ID FK
        number CATEGORY_ID FK
        number BUDGET_MONTH
        number BUDGET_YEAR
        number BUDGET_AMOUNT
    }
    SAVINGS_GOALS {
        number GOAL_ID PK
        number USER_ID FK
        varchar GOAL_NAME
        number TARGET_AMOUNT
        number SAVED_AMOUNT
        date TARGET_DATE
        varchar STATUS
    }
    RECURRING_TRANSACTIONS {
        number RECURRING_ID PK
        number USER_ID FK
        number CATEGORY_ID FK
        varchar TITLE
        number AMOUNT
        varchar FREQUENCY
        date NEXT_DUE_DATE
    }
```

---

## 10. Data Flow Diagrams (DFD)

### Level 0 DFD (Context Diagram)
```mermaid
flowchart LR
    User(["User"]) -- "Login, Transactions, Budgets, CSV/XLSX" --> System["EXPENZ System"]
    System -- "KPIs, Charts, Alerts, PDF/Excel Reports" --> User
    System <--> DB[("Oracle SQL Database")]
    DB --> PBI["Microsoft Power BI"]
```

### Level 1 DFD
```mermaid
flowchart TD
    User(["User"]) --> P1["1.0 Auth & Profile"]
    P1 <--> D1[("USERS / CATEGORIES")]
    User --> P2["2.0 Transaction & Recurring Engine"]
    P2 <--> D2[("TRANSACTIONS / RECURRING")]
    D2 --> P3["3.0 Budget & Alert Engine"]
    P3 <--> D3[("BUDGETS")]
    D2 --> P4["4.0 Analytics & Insights (Pandas/NumPy)"]
    User --> P5["5.0 Savings Goals Tracker"]
    P5 <--> D5[("SAVINGS_GOALS")]
    D2 --> P6["6.0 Report & Power BI Exporter"]
    P6 --> Out(["PDF / Excel / CSV / Power BI"])
```

---

## 11. Implementation
The codebase follows a clean modular architecture:
- `database/connection.py` & `database/queries.py`: Parameterized SQL execution, Oracle identity `RETURNING INTO` support, and SQLite dev adapter.
- `modules/authentication.py`: Registration, `bcrypt` hashing, session timeout validation, profile updates, password changes.
- `modules/transactions.py` & `modules/categories.py`: Full CRUD, Indian Rupee (`₹`) formatting, search, multi-filters, unused category deletion checks.
- `modules/budgets.py`, `modules/savings.py`, `modules/recurring.py`: Budget thresholds (`50/75/90/100%`), savings progress & auto-completion, idempotent recurring generation.
- `modules/analytics.py` & `modules/insights.py`: Pandas/NumPy aggregations, Financial Health Score, MoM category comparisons, Financial Calendar.
- `modules/reports.py`: CSV/Excel import with row-level validation & duplicate prevention, plus ReportLab Monthly/Yearly PDFs and OpenPyXL Excel exports.
- `components/`: Custom fintech Light/Dark CSS (`styling.py`), sidebar with Global Search & Notification Center (`sidebar.py`), KPI & SVG empty-state cards (`cards.py`), and Plotly visualizations (`charts.py`).

---

## 12. Application Screens & UI Layout
1. **Authentication & 1-Click Demo Screen**: Sign In, Create Account (auto-seeding 18 categories), and 1-Click Commercial Demo Mode.
2. **Overview Dashboard**: 8 KPI cards, active Budget Alerts banner, 4 interactive Plotly charts, Budget progress bars, Top Categories table, and Recent Transactions.
3. **Transactions & Categories**: Tabbed History/Add/Edit-Delete workflows with search and multi-filter controls.
4. **Budgets, Savings Goals & Recurring**: Real-time utilization bars, 1-click savings contributions, and scheduled rule runner.
5. **Analytics, Insights & Calendar**: Custom date-range analysis, Health Score meter, actionable saving suggestions, and monthly daily cashflow calendar.
6. **Import/Export & Power BI Hub**: One-click CSV/Excel/PDF downloads and live previews of all 5 Power BI datasets.

---

## 13. Testing
Automated verification is implemented in `tests/` using `pytest` and Streamlit's `AppTest` framework:
- **Database Tests (`test_database.py`)**: Oracle primary config preservation, SQLite adapter connectivity, schema tables/views, FK constraint enforcement, Power BI view generation.
- **Authentication Tests (`test_authentication.py`)**: `bcrypt` hashing verification, duplicate username/email rejection, profile & password updates, strict cross-user data isolation.
- **Transactions & Categories Tests (`test_transactions_categories.py`)**: INR formatting, category deletion protection when referenced, transaction CRUD, search/filtering, negative-amount rejection.
- **Budgets, Savings & Recurring Tests (`test_budgets_savings_recurring.py`)**: 50/75/90/100% alert classification, goal auto-completion, duplicate-free recurring generation.
- **Analytics, Insights & Reports Tests (`test_analytics_insights_reports.py`)**: 8 KPIs, monthly/weekday-weekend analytics, health score, real insights, CSV/Excel import duplicate detection, PDF/Excel/CSV export validation.
- **End-to-End Streamlit UI Tests (`test_e2e_streamlit.py`)**: Launches `app.py`, activates Demo Mode, and navigates every page without runtime exceptions.

---

## 14. Results
All modules operate against real relational database queries with zero hardcoded dashboard metrics. Every transaction addition, edit, deletion, or CSV import immediately updates all 8 dashboard KPIs, budget utilization percentages, alert notifications, Plotly visualizations, financial insights, and downloadable PDF/Excel/Power BI datasets.

---

## 15. Future Scope
- Automated bank statement PDF/OCR parsing and UPI SMS webhook ingestion.
- Predictive monthly expense forecasting using time-series regression (`scikit-learn` / `statsmodels`).
- Shared household or split-group expense workspaces.
- Scheduled email delivery of Monthly PDF financial summaries.

---

## 16. Conclusion
EXPENZ demonstrates how modern Python data science tools (Pandas, NumPy, Plotly), relational database engineering (Oracle SQL), and BI platforms (Microsoft Power BI) integrate seamlessly into a production-quality personal finance application suitable for both academic evaluation and real-world daily financial management.

---

## 17. References
1. Streamlit Documentation — https://docs.streamlit.io/
2. `python-oracledb` Official Documentation — https://python-oracledb.readthedocs.io/
3. Pandas User Guide — https://pandas.pydata.org/docs/
4. Plotly Python Graphing Library — https://plotly.com/python/
5. ReportLab User Guide — https://www.reportlab.com/docs/reportlab-userguide.pdf
6. Microsoft Power BI & DAX Documentation — https://learn.microsoft.com/en-us/power-bi/
