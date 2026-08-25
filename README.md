# 💰 Smart Expense Manager

A web-based personal finance management application built with **Python and Flask** that helps users track their expenses, manage budgets, and understand their spending through category and monthly analysis.

---

## 📌 Project Overview

Managing personal expenses manually can make it difficult to understand where money is being spent.

**Smart Expense Manager** provides a simple dashboard where users can:

- Add and manage expenses
- Categorize spending
- Set monthly category budgets
- Track total spending
- Monitor remaining budget
- Analyze spending by category
- Analyze monthly spending
- Edit and delete expenses
- Create and delete budgets
- Manage their own account

The system provides a centralized dashboard to help users understand their financial activity.

---

## ✨ Features

### 👤 User Management

- User registration
- User login
- User logout
- Session-based authentication
- Each user's expenses and budgets are separated

### 💳 Expense Management

- Add expenses
- Edit expenses
- Delete expenses
- Expense categories
- Expense descriptions
- Expense dates
- Expense amount tracking

### 💰 Budget Management

- Create category-based budgets
- Set monthly budgets
- View budget usage
- View remaining budget
- Budget status indicators
- Edit/update existing category budgets
- Delete budgets

### 📊 Financial Dashboard

The dashboard displays:

- Total spent
- Total budget
- Remaining budget
- Number of expenses
- Number of categories
- Category analysis
- Monthly analysis
- Budget analysis

### 🔎 Expense Filtering

Expenses can be filtered by:

- Category
- Month

### 📈 Spending Analysis

The application provides:

- Spending by category
- Monthly spending analysis
- Category-wise expense totals
- Monthly expense totals
- Budget vs spending comparison

---

## 🛠️ Technologies Used

| Technology | Purpose |
|------------|---------|
| Python | Backend programming |
| Flask | Web application framework |
| SQLite | Database |
| HTML | Web page structure |
| CSS | User interface styling |
| JavaScript | Charts and interactive features |
| Jinja2 | Flask template rendering |

---

## 🏗️ Project Structure

```text
smart-expense-manager/
│
├── app.py
├── database.py
├── requirements.txt
├── README.md
├── .gitignore
│
├── templates/
│   ├── home.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── add_expense.html
│   ├── edit_expense.html
│   └── budget.html
│
├── static/
│   ├── css/
│   ├── js/
│   └── images/
│
└── venv/