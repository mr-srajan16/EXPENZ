# 💎 EXPENZ — Smart Personal Finance & Expense Management System

**EXPENZ** is a commercial-grade Personal Expense Tracker, Budget Manager, and Financial Analytics Platform built with **Python, Streamlit, Oracle SQL, Pandas, NumPy, Plotly, ReportLab, OpenPyXL, and Microsoft Power BI**.

---

## ✨ Key Features

- **Secure Multi-User Authentication**: Registration, login/logout, `bcrypt` password hashing, session expiration, profile editing, password change, and strict user-level data isolation.
- **Executive Financial Dashboard**: 8 live KPI cards (Total Balance, Total Income, Total Expenses, Total Savings, Monthly Budget, Remaining Budget, Savings Rate, Monthly Expense Change), interactive Plotly charts, budget utilization bars, and recent activity.
- **Complete Transaction Management**: Add/Edit/Delete income & expenses in Indian Rupees (`₹`), search, multi-criteria filtering (date, category, payment method, type), and confirmation before deletion.
- **Customizable Categories**: 13 default expense categories + income categories with custom icons, color tags, and safe deletion protection.
- **Smart Budget Engine & Alerts**: Overall monthly and category-wise budgets with automatic warnings at **50% (Normal)**, **75% (Warning)**, **90% (Critical)**, and **100% (Budget Exceeded)**.
- **Financial Analytics & Calendar**: Monthly/yearly comparisons, weekday vs weekend spending, highest/lowest spending months, average daily expense, composite Financial Health Score, and daily Financial Calendar.
- **Savings Goals & Recurring Rules**: Target tracking with auto-completion and idempotent Daily/Weekly/Monthly/Yearly recurring transaction generation with duplicate prevention.
- **Real-Data Financial Insights**: Automatic MoM shifts, category concentration, savings rate analysis, and actionable saving suggestions computed directly from database records.
- **Import & Export**: Validated CSV/Excel import with duplicate detection, styled Excel workbooks, CSV exports, and formal Monthly & Yearly PDF reports.
- **Microsoft Power BI Hub**: 5 normalized SQL analytical views, DAX measures, live view previews, and step-by-step integration guide.
- **Light & Dark Mode + 1-Click Demo Mode**: Fintech navy/purple/green theme with instant realistic 4-month demo data.

---

## 📁 Project Structure

```
EXPENZ/
├── app.py
├── config.py
├── requirements.txt
├── .env.example
├── README.md
├── database/
│   ├── connection.py
│   ├── queries.py
│   ├── schema.sql
│   ├── sqlite_schema.sql
│   └── seed_data.sql
├── modules/
│   ├── authentication.py
│   ├── dashboard.py
│   ├── transactions.py
│   ├── categories.py
│   ├── budgets.py
│   ├── analytics.py
│   ├── savings.py
│   ├── recurring.py
│   ├── insights.py
│   ├── reports.py
│   └── demo.py
├── components/
│   ├── styling.py
│   ├── sidebar.py
│   ├── cards.py
│   └── charts.py
├── powerbi/
│   ├── sql_views.sql
│   ├── dax_measures.md
│   ├── export_datasets.py
│   └── setup_guide.md
├── docs/
│   ├── PROJECT_REPORT.md
│   ├── USER_GUIDE.md
│   └── VIVA_QA.md
├── exports/
└── tests/
```

---

## 🛠️ Installation & Setup

### 1. Create Virtual Environment & Install Packages
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Database (Oracle SQL Primary)
Copy `.env.example` to `.env` and fill in your Oracle credentials:
```ini
EXPENZ_DB_BACKEND=oracle
ORACLE_HOST=localhost
ORACLE_PORT=1521
ORACLE_SERVICE_NAME=XEPDB1
ORACLE_USER=expenz_user
ORACLE_PASSWORD=your_oracle_password
```
Execute `database/schema.sql` in Oracle SQL*Plus / SQL Developer (or let EXPENZ auto-initialize tables on first connection).

> **Local Development Adapter Note:** If Oracle Database is not running on your local machine during development/testing, you can explicitly launch with `EXPENZ_DB_BACKEND=sqlite` or click **Use Local SQLite Development Adapter** on the connection screen. The sidebar always displays the active backend (`Oracle SQL` vs `SQLite Dev Adapter`).

### 3. Run the Application
```powershell
streamlit run app.py
```

### 4. Run Automated Tests
```powershell
pytest -v tests/
```

---

## 📚 Documentation

- [Full Academic Project Report](docs/PROJECT_REPORT.md)
- [Database Setup & User Guide](docs/USER_GUIDE.md)
- [Power BI Setup Guide](powerbi/setup_guide.md)
- [Power BI DAX Measures](powerbi/dax_measures.md)
- [Viva Questions & Answers](docs/VIVA_QA.md)
