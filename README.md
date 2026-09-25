# 💰 Smart Expense Manager

A modern, full-stack personal finance and cash flow management application built with **Python, Flask, SQLite, and Chart.js**. Track expenses and income, manage category budgets, forecast monthly spending, analyze cash flows, and export financial data with an elegant, responsive Dark/Light theme.

---

## 📌 Project Overview

Managing personal finances manually can make it difficult to understand where money is going and whether you are living within your means.

**Smart Expense Manager** provides a centralized, real-time dashboard where users can:

- **Track Inflows & Outflows**: Record daily expenses and income streams with categories, descriptions, dates, and payment modes.
- **Set & Monitor Budgets**: Define monthly spending limits per category with visual progress indicators and early overspend warnings.
- **Smart Analytics & Projections**: Forecast anticipated end-of-month spend using a daily burn-rate engine and receive proactive financial insights.
- **Analyze Cash Flow**: Compare income vs. expenses, calculate true net savings, and track your overall savings rate.
- **Payment Method Distribution**: Understand spending habits across UPI/QR, Credit Cards, Debit Cards, Cash, and Net Banking.
- **Synchronized Multidimensional Filtering**: Instant search and filtering across months, categories, transaction types, and payment modes.
- **Data Portability**: Export complete financial records anytime to **CSV** or **JSON**.
- **Personalized Experience**: Choose your preferred currency symbol (₹, $, €, £, ¥, etc.) and toggle seamlessly between **Dark** and **Light** modes.

---

## ✨ Features

### 👤 User Management & Security
- User registration with secure **PBKDF2/scrypt password hashing**.
- Automatic, seamless migration of legacy accounts to secure password hashes.
- Session-based authentication with secure cookie configuration.
- Profile customization: update display name, preferred currency symbol, and change password.
- Multi-user isolation: complete data separation per user account.

### 💳 Expense & Income Tracking
- Record both **Expenses (Outflows)** and **Income (Inflows)**.
- Category auto-suggestions with emoji badges (Food 🍔, Travel ✈️, Shopping 🛍️, Salary 💼, etc.).
- Payment mode tagging: UPI, Credit Card, Debit Card, Cash, Net Banking, and Other.
- Edit and delete transaction records with instant recalculation.

### 🎯 Budget Management
- Monthly category-based budget allocation.
- Visual, color-coded progress bars with real-time usage percentages:
  - 🟢 **Safe** (< 60% used)
  - 🟡 **Moderate** (60% - 84% used)
  - 🟠 **Critical** (85% - 99% used)
  - 🔴 **Exceeded** (≥ 100% used)
- **Clone Last Month's Budgets**: One-click budget setup copying previous month configurations.
- Delete or adjust active monthly budgets on the fly.

### 📊 Real-Time Financial Dashboard
- **KPI Summary Cards**:
  - Total Income
  - Total Expenses
  - Net Savings / Deficit
  - Savings Rate (%)
  - Monthly Budget Utilization & Buffer
  - Total Transaction Count
- **Automated Smart Financial Insights**: Actionable recommendations, budget alerts, and category concentration warnings.
- **Visual Charts (Chart.js)**:
  - **Spending by Category**: Doughnut chart with percentage tooltips.
  - **Payment Mode Breakdown**: Distribution across payment methods.
  - **Monthly Cash Flow Trend**: Grouped bar chart comparing monthly income vs. expenses.

### 🔎 Synchronized Filtering & Search
- Full-text keyword search across transaction descriptions and categories.
- Filter simultaneously by Month, Category, Transaction Type, and Payment Mode.
- All KPI cards, charts, and budget progress automatically synchronize with active filters.

### 💾 Data Export
- **Export to CSV**: Download standard spreadsheet format ready for Excel, Google Sheets, or tax filing.
- **Export to JSON**: Download complete structured data backup including expenses and budgets.

### 🌓 Modern Design System
- Built with a clean, responsive fintech design system.
- Full **Dark Mode** and **Light Mode** support with instant toggle and local storage persistence.
- Fully responsive across desktop, tablet, and mobile devices.

---

## 🛠️ Technologies Used

| Technology | Purpose |
|------------|---------|
| **Python** | Core application logic and data processing |
| **Flask** | Web framework and routing |
| **SQLite** | Local embedded relational database |
| **Chart.js** | Interactive data visualizations and charts |
| **Werkzeug** | Cryptographic password hashing and security |
| **HTML5 & CSS3** | Semantic markup and custom modern CSS variables |
| **Jinja2** | Template inheritance and dynamic rendering |

---

## 🏗️ Project Structure

```text
smart-expense-manager/
├── app.py              # Main Flask application and route handlers
├── database.py         # SQLite connection manager and safe migrations
├── analytics.py        # Forecasting, budget health, and insights engine
├── requirements.txt    # Application dependencies
├── README.md           # Documentation
├── expense.db          # SQLite database (auto-migrated)
│
├── templates/          # Jinja2 template components
│   ├── base.html       # Master layout with theme switcher & navigation
│   ├── home.html       # Landing page with live preview
│   ├── login.html      # User login
│   ├── register.html   # Account registration with currency picker
│   ├── dashboard.html  # Main analytics dashboard & transactions
│   ├── add_expense.html# Record new expense or income
│   ├── edit_expense.html# Update existing transaction
│   ├── budget.html     # Monthly budget management & cloning
│   └── settings.html   # Profile, currency, and password settings
│
├── static/
│   └── css/
│       └── style.css   # Modern design system (Dark/Light mode)
│
└── tests/
    └── test_app.py     # Automated test suite (100% passing)
```

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.7+ installed.

### 2. Installation
Clone the repository and install the dependencies:
```bash
pip install -r requirements.txt
```

### 3. Run the Application
Start the Flask development server:
```bash
python app.py
```
Open your browser and navigate to:
```
http://127.0.0.1:5000
```

### 4. Running the Automated Test Suite
Run the test suite using Python's built-in `unittest` runner:
```bash
python -m unittest discover tests -v
```

---

## 🔒 Security & Data Integrity

- Passwords are never stored in plaintext; all credentials use PBKDF2/scrypt cryptographic salts.
- Automatic database migrations ensure schema updates without risking existing data.
- Foreign key constraints are enforced (`PRAGMA foreign_keys = ON;`) with cascading cleanups.
- HTTP-only session cookies with `Lax` SameSite protection.