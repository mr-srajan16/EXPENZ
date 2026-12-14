# EXPENZ — Power BI DAX Measures Reference

Use these DAX measures in Microsoft Power BI Desktop after loading the 5 SQL views (`VW_TRANSACTIONS_DETAIL`, `VW_MONTHLY_SUMMARY`, `VW_CATEGORY_EXPENSES`, `VW_BUDGET_UTILIZATION`, `VW_SAVINGS_GOALS_PROGRESS`).

---

## 1. Financial Overview Measures

```dax
Total Income =
CALCULATE(
    SUM(VW_TRANSACTIONS_DETAIL[AMOUNT]),
    VW_TRANSACTIONS_DETAIL[TX_TYPE] = "Income"
)

Total Expenses =
CALCULATE(
    SUM(VW_TRANSACTIONS_DETAIL[AMOUNT]),
    VW_TRANSACTIONS_DETAIL[TX_TYPE] = "Expense"
)

Net Balance = [Total Income] - [Total Expenses]

Savings Rate % =
DIVIDE([Net Balance], [Total Income], 0)

Transaction Count = COUNTROWS(VW_TRANSACTIONS_DETAIL)
```

---

## 2. Monthly Trends & Time Intelligence

```dax
Previous Month Expense =
CALCULATE(
    [Total Expenses],
    DATEADD('DateTable'[Date], -1, MONTH)
)

MoM Expense Change % =
DIVIDE([Total Expenses] - [Previous Month Expense], [Previous Month Expense], 0)

Average Daily Expense =
DIVIDE(
    [Total Expenses],
    DISTINCTCOUNT(VW_TRANSACTIONS_DETAIL[TX_DATE]),
    0
)

Average Monthly Savings =
AVERAGEX(
    VALUES(VW_MONTHLY_SUMMARY[YEAR_MONTH]),
    CALCULATE(SUM(VW_MONTHLY_SUMMARY[NET_SAVINGS]))
)
```

---

## 3. Expense Categories Measures

```dax
Category Spend Share % =
DIVIDE(
    [Total Expenses],
    CALCULATE([Total Expenses], ALL(VW_TRANSACTIONS_DETAIL[CATEGORY_NAME])),
    0
)

Top Spending Category =
TOPN(
    1,
    VALUES(VW_TRANSACTIONS_DETAIL[CATEGORY_NAME]),
    [Total Expenses],
    DESC
)
```

---

## 4. Budget Analysis Measures

```dax
Total Budgeted = SUM(VW_BUDGET_UTILIZATION[BUDGET_AMOUNT])

Total Budget Spent = SUM(VW_BUDGET_UTILIZATION[ACTUAL_SPENT])

Remaining Budget = [Total Budgeted] - [Total Budget Spent]

Budget Utilization % =
DIVIDE([Total Budget Spent], [Total Budgeted], 0)

Budget Health Flag =
VAR Pct = [Budget Utilization %]
RETURN
SWITCH(
    TRUE(),
    Pct >= 1.00, "Budget Exceeded",
    Pct >= 0.90, "Critical Warning",
    Pct >= 0.75, "Warning",
    Pct >= 0.50, "Normal Notification",
    "Healthy"
)
```

---

## 5. Savings Analysis Measures

```dax
Total Savings Target = SUM(VW_SAVINGS_GOALS_PROGRESS[TARGET_AMOUNT])

Total Saved Toward Goals = SUM(VW_SAVINGS_GOALS_PROGRESS[SAVED_AMOUNT])

Goals Completion % =
DIVIDE([Total Saved Toward Goals], [Total Savings Target], 0)

Completed Goals Count =
CALCULATE(
    COUNTROWS(VW_SAVINGS_GOALS_PROGRESS),
    VW_SAVINGS_GOALS_PROGRESS[STATUS] = "Completed"
)

Pending Goals Count =
CALCULATE(
    COUNTROWS(VW_SAVINGS_GOALS_PROGRESS),
    VW_SAVINGS_GOALS_PROGRESS[STATUS] = "Pending"
)
```
