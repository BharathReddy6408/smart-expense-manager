import csv
import io
import json
import os
from datetime import date, datetime
from functools import wraps

from flask import (
    Flask,
    Response,
    g,
    jsonify,
    render_template,
    request,
    session,
    redirect,
    url_for,
    flash
)
from werkzeug.security import check_password_hash, generate_password_hash

from analytics import (
    calculate_budget_status,
    calculate_monthly_forecast,
    generate_smart_insights,
    get_category_meta,
)
from database import get_db_connection, init_db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "smart-expense-manager-production-secret-key-3882")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


# ============================================================
# DATABASE CONTEXT
# ============================================================

def get_db():
    """Retrieve connection from application context or create a new one."""
    if "db" not in g:
        g.db = get_db_connection()
    return g.db


@app.teardown_appcontext
def close_db(error):
    """Safely close database connection on request teardown."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ============================================================
# CONTEXT PROCESSORS & HELPERS
# ============================================================

@app.context_processor
def inject_global_data():
    """Inject common template data like active user and currency."""
    currency = "₹"
    user_name = "User"
    user_email = ""
    is_authenticated = "user_id" in session

    if is_authenticated:
        conn = get_db()
        user = conn.execute(
            "SELECT name, email, currency FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()
        if user:
            user_name = user["name"]
            user_email = user["email"]
            currency = user["currency"] or "₹"

    return {
        "current_user": {
            "is_authenticated": is_authenticated,
            "id": session.get("user_id"),
            "name": user_name,
            "email": user_email,
            "currency": currency,
        },
        "current_year": date.today().year,
        "current_month_str": date.today().strftime("%Y-%m"),
    }


def login_required(func):
    """Decorator to enforce user authentication for protected routes."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper


# ============================================================
# AUTHENTICATION
# ============================================================

@app.route("/")
def home():
    """Landing marketing page."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register a new user account with secure password hashing."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        currency = request.form.get("currency", "₹").strip() or "₹"

        if not name or not email or not password:
            flash("All fields are required.", "danger")
            return redirect(url_for("register"))

        if "@" not in email or "." not in email:
            flash("Please enter a valid email address.", "danger")
            return redirect(url_for("register"))

        if len(password) < 4:
            flash("Password must be at least 4 characters long.", "danger")
            return redirect(url_for("register"))

        conn = get_db()
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            flash("An account with this email already exists. Please log in.", "warning")
            return redirect(url_for("login"))

        hashed_password = generate_password_hash(password)
        conn.execute(
            """
            INSERT INTO users (name, email, password, currency)
            VALUES (?, ?, ?, ?)
            """,
            (name, email, hashed_password, currency)
        )
        conn.commit()

        flash("Registration successful! You can now log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """
    Log in user with password verification and automatic
    upgrade of legacy plaintext passwords to secure hashes.
    """
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please provide both email and password.", "danger")
            return render_template("login.html")

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        authenticated = False
        upgrade_hash = False

        if user:
            stored_pwd = user["password"]
            # 1. Check if hash matches
            try:
                if check_password_hash(stored_pwd, password):
                    authenticated = True
            except Exception:
                authenticated = False

            # 2. Check legacy plaintext fallback
            if not authenticated and stored_pwd == password:
                authenticated = True
                upgrade_hash = True

            if authenticated:
                # Automatically upgrade plaintext password in database
                if upgrade_hash:
                    new_hash = generate_password_hash(password)
                    conn.execute("UPDATE users SET password = ? WHERE id = ?", (new_hash, user["id"]))
                    conn.commit()

                session.clear()
                session["user_id"] = user["id"]
                session["user_name"] = user["name"]
                flash(f"Welcome back, {user['name']}!", "success")
                return redirect(url_for("dashboard"))

        flash("Invalid email or password. Please try again.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Clear session and log out user."""
    session.clear()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for("home"))


# ============================================================
# DASHBOARD
# ============================================================

@app.route("/dashboard")
@login_required
def dashboard():
    """Comprehensive dashboard with synchronized filtering and smart metrics."""
    user_id = session["user_id"]
    conn = get_db()

    # User preferences
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    currency = user["currency"] if user and "currency" in user.keys() and user["currency"] else "₹"

    # Query filter parameters
    selected_month = request.args.get("month", "").strip()
    selected_category = request.args.get("category", "").strip()
    selected_type = request.args.get("type", "").strip().lower()
    selected_payment = request.args.get("payment_method", "").strip()
    search_query = request.args.get("q", "").strip()

    # Available distinct categories and months for filter dropdowns
    cat_rows = conn.execute(
        "SELECT DISTINCT category FROM expenses WHERE user_id = ? ORDER BY category",
        (user_id,)
    ).fetchall()
    categories = [r["category"] for r in cat_rows]

    month_rows = conn.execute(
        "SELECT DISTINCT substr(date, 1, 7) AS month FROM expenses WHERE user_id = ? ORDER BY month DESC",
        (user_id,)
    ).fetchall()
    months = [r["month"] for r in month_rows]

    today_month = date.today().strftime("%Y-%m")
    if today_month not in months:
        months.insert(0, today_month)

    # Base filter condition
    filter_clauses = ["user_id = ?"]
    filter_params = [user_id]

    if selected_month:
        filter_clauses.append("substr(date, 1, 7) = ?")
        filter_params.append(selected_month)

    if selected_category:
        filter_clauses.append("category = ?")
        filter_params.append(selected_category)

    if selected_type in ("expense", "income"):
        filter_clauses.append("type = ?")
        filter_params.append(selected_type)

    if selected_payment:
        filter_clauses.append("payment_method = ?")
        filter_params.append(selected_payment)

    if search_query:
        filter_clauses.append("(description LIKE ? OR category LIKE ?)")
        filter_params.extend([f"%{search_query}%", f"%{search_query}%"])

    filter_sql = " AND ".join(filter_clauses)

    # 1. Filtered Transactions List
    tx_sql = f"""
        SELECT id, user_id, amount, category, description, date, type, payment_method
        FROM expenses
        WHERE {filter_sql}
        ORDER BY date DESC, id DESC
    """
    transactions = conn.execute(tx_sql, filter_params).fetchall()

    # 2. KPI Totals (Synchronized with active filters)
    expense_sql = f"SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE {filter_sql} AND type = 'expense'"
    total_spent = float(conn.execute(expense_sql, filter_params).fetchone()["total"])

    income_sql = f"SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE {filter_sql} AND type = 'income'"
    total_income = float(conn.execute(income_sql, filter_params).fetchone()["total"])

    net_balance = total_income - total_spent
    savings_rate = round((net_balance / total_income * 100), 1) if total_income > 0 else 0.0

    count_sql = f"SELECT COUNT(*) AS total FROM expenses WHERE {filter_sql}"
    total_tx_count = int(conn.execute(count_sql, filter_params).fetchone()["total"])

    cat_count_sql = f"SELECT COUNT(DISTINCT category) AS total FROM expenses WHERE {filter_sql}"
    active_cat_count = int(conn.execute(cat_count_sql, filter_params).fetchone()["total"])

    # 3. Monthly Budgets
    active_budget_month = selected_month or today_month
    budget_rows = conn.execute(
        """
        SELECT id, category, amount, month
        FROM budgets
        WHERE user_id = ? AND month = ?
        ORDER BY category
        """,
        (user_id, active_budget_month)
    ).fetchall()

    total_budget = sum([float(b["amount"]) for b in budget_rows])
    budget_analysis = []

    for b in budget_rows:
        spent_row = conn.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS spent
            FROM expenses
            WHERE user_id = ? AND category = ? AND substr(date, 1, 7) = ? AND type = 'expense'
            """,
            (user_id, b["category"], b["month"])
        ).fetchone()

        spent_val = float(spent_row["spent"] or 0)
        status_info = calculate_budget_status(b["amount"], spent_val)
        meta = get_category_meta(b["category"])

        budget_analysis.append({
            "id": b["id"],
            "category": b["category"],
            "month": b["month"],
            "budget": float(b["amount"]),
            "spent": spent_val,
            "remaining": status_info["remaining"],
            "percent": status_info["percent"],
            "status": status_info["status"],
            "level": status_info["level"],
            "badge": status_info["badge"],
            "color": meta["color"],
            "icon": meta["icon"]
        })

    remaining_budget = total_budget - total_spent if selected_month == active_budget_month else (total_budget - sum(b["spent"] for b in budget_analysis))

    # 4. Category Breakdown for Charts (Expenses only)
    cat_breakdown_sql = f"""
        SELECT category, COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE {filter_sql} AND type = 'expense'
        GROUP BY category
        ORDER BY total DESC
    """
    cat_breakdown_rows = conn.execute(cat_breakdown_sql, filter_params).fetchall()
    category_labels = []
    category_values = []
    category_colors = []

    for row in cat_breakdown_rows:
        category_labels.append(row["category"])
        category_values.append(float(row["total"]))
        category_colors.append(get_category_meta(row["category"])["color"])

    top_category = {"category": category_labels[0], "total": category_values[0]} if category_labels else None

    # 5. Monthly Comparison (Inflow vs Outflow for last 6 months)
    monthly_rows = conn.execute(
        """
        SELECT 
            substr(date, 1, 7) AS month,
            COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0) AS expense_total,
            COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0) AS income_total
        FROM expenses
        WHERE user_id = ?
        GROUP BY substr(date, 1, 7)
        ORDER BY month ASC
        LIMIT 12
        """,
        (user_id,)
    ).fetchall()

    monthly_labels = [r["month"] for r in monthly_rows]
    monthly_expenses = [float(r["expense_total"]) for r in monthly_rows]
    monthly_incomes = [float(r["income_total"]) for r in monthly_rows]

    # 6. Payment Method Breakdown (Expenses)
    pm_rows = conn.execute(
        f"""
        SELECT payment_method, COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE {filter_sql} AND type = 'expense'
        GROUP BY payment_method
        ORDER BY total DESC
        """,
        filter_params
    ).fetchall()
    payment_labels = [r["payment_method"] or "Cash" for r in pm_rows]
    payment_values = [float(r["total"]) for r in pm_rows]

    # 7. Run-rate forecast and Smart Insights
    # Current month spending
    current_month_spent_row = conn.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ? AND substr(date, 1, 7) = ? AND type = 'expense'
        """,
        (user_id, today_month)
    ).fetchone()
    forecast = calculate_monthly_forecast(current_month_spent_row["total"])

    smart_insights = generate_smart_insights(
        total_income=total_income,
        total_spent=total_spent,
        total_budget=total_budget,
        budget_analysis=budget_analysis,
        top_category=top_category,
        forecast=forecast,
        currency=currency
    )

    return render_template(
        "dashboard.html",
        transactions=transactions,
        categories=categories,
        months=months,
        selected_category=selected_category,
        selected_month=selected_month,
        selected_type=selected_type,
        selected_payment=selected_payment,
        search_query=search_query,
        total_spent=total_spent,
        total_income=total_income,
        net_balance=net_balance,
        savings_rate=savings_rate,
        total_budget=total_budget,
        remaining_budget=remaining_budget,
        total_tx_count=total_tx_count,
        active_cat_count=active_cat_count,
        budget_analysis=budget_analysis,
        active_budget_month=active_budget_month,
        category_labels=category_labels,
        category_values=category_values,
        category_colors=category_colors,
        monthly_labels=monthly_labels,
        monthly_expenses=monthly_expenses,
        monthly_incomes=monthly_incomes,
        payment_labels=payment_labels,
        payment_values=payment_values,
        forecast=forecast,
        smart_insights=smart_insights,
        currency=currency,
    )


# ============================================================
# EXPENSE & INCOME MANAGEMENT
# ============================================================

@app.route("/add-expense", methods=["GET", "POST"])
@login_required
def add_expense():
    """Add a new expense or income record."""
    user_id = session["user_id"]
    conn = get_db()

    if request.method == "POST":
        tx_type = request.form.get("type", "expense").strip().lower()
        if tx_type not in ("expense", "income"):
            tx_type = "expense"

        category = request.form.get("category", "").strip()
        amount_text = request.form.get("amount", "").strip()
        expense_date = request.form.get("date", "").strip() or str(date.today())
        payment_method = request.form.get("payment_method", "Cash").strip() or "Cash"
        description = request.form.get("description", "").strip()

        if not category or not amount_text:
            flash("Category and amount are required.", "danger")
            return redirect(url_for("add_expense"))

        try:
            amount = float(amount_text)
            if amount <= 0:
                raise ValueError()
        except ValueError:
            flash("Amount must be a valid positive number.", "danger")
            return redirect(url_for("add_expense"))

        conn.execute(
            """
            INSERT INTO expenses (user_id, amount, category, description, date, type, payment_method)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, amount, category, description, expense_date, tx_type, payment_method)
        )
        conn.commit()

        flash(f"{tx_type.capitalize()} of {amount:,.2f} added successfully!", "success")
        return redirect(url_for("dashboard"))

    # Fetch user's prior categories for auto-suggestions
    cats = conn.execute(
        "SELECT DISTINCT category FROM expenses WHERE user_id = ? ORDER BY category",
        (user_id,)
    ).fetchall()
    user_categories = [r["category"] for r in cats]

    return render_template(
        "add_expense.html",
        today=str(date.today()),
        user_categories=user_categories
    )


@app.route("/edit-expense/<int:expense_id>", methods=["GET", "POST"])
@login_required
def edit_expense(expense_id):
    """Edit an existing expense or income entry."""
    user_id = session["user_id"]
    conn = get_db()

    expense = conn.execute(
        "SELECT * FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, user_id)
    ).fetchone()

    if not expense:
        flash("Record not found or access denied.", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        tx_type = request.form.get("type", "expense").strip().lower()
        if tx_type not in ("expense", "income"):
            tx_type = "expense"

        category = request.form.get("category", "").strip()
        amount_text = request.form.get("amount", "").strip()
        expense_date = request.form.get("date", "").strip() or str(date.today())
        payment_method = request.form.get("payment_method", "Cash").strip() or "Cash"
        description = request.form.get("description", "").strip()

        if not category or not amount_text:
            flash("Category and amount are required.", "danger")
            return redirect(url_for("edit_expense", expense_id=expense_id))

        try:
            amount = float(amount_text)
            if amount <= 0:
                raise ValueError()
        except ValueError:
            flash("Amount must be a valid positive number.", "danger")
            return redirect(url_for("edit_expense", expense_id=expense_id))

        conn.execute(
            """
            UPDATE expenses
            SET amount = ?, category = ?, description = ?, date = ?, type = ?, payment_method = ?
            WHERE id = ? AND user_id = ?
            """,
            (amount, category, description, expense_date, tx_type, payment_method, expense_id, user_id)
        )
        conn.commit()

        flash("Record updated successfully.", "success")
        return redirect(url_for("dashboard"))

    cats = conn.execute(
        "SELECT DISTINCT category FROM expenses WHERE user_id = ? ORDER BY category",
        (user_id,)
    ).fetchall()
    user_categories = [r["category"] for r in cats]

    return render_template(
        "edit_expense.html",
        expense=expense,
        user_categories=user_categories
    )


@app.route("/delete-expense/<int:expense_id>", methods=["POST"])
@login_required
def delete_expense(expense_id):
    """Delete an expense or income record."""
    user_id = session["user_id"]
    conn = get_db()

    conn.execute(
        "DELETE FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, user_id)
    )
    conn.commit()

    flash("Record deleted successfully.", "info")
    return redirect(url_for("dashboard"))


# ============================================================
# BUDGET MANAGEMENT
# ============================================================

@app.route("/budget", methods=["GET", "POST"])
@login_required
def budget():
    """Create, view, and monitor monthly category budgets."""
    user_id = session["user_id"]
    conn = get_db()
    current_month = date.today().strftime("%Y-%m")
    selected_month = request.args.get("month", current_month).strip()

    if request.method == "POST":
        category = request.form.get("category", "").strip()
        amount_text = request.form.get("amount", "").strip()
        month = request.form.get("month", "").strip() or current_month

        if not category or not amount_text or not month:
            flash("All budget fields are required.", "danger")
            return redirect(url_for("budget", month=month))

        try:
            amount = float(amount_text)
            if amount <= 0:
                raise ValueError()
        except ValueError:
            flash("Budget amount must be a positive number.", "danger")
            return redirect(url_for("budget", month=month))

        existing = conn.execute(
            "SELECT id FROM budgets WHERE user_id = ? AND category = ? AND month = ?",
            (user_id, category, month)
        ).fetchone()

        if existing:
            conn.execute(
                "UPDATE budgets SET amount = ? WHERE id = ? AND user_id = ?",
                (amount, existing["id"], user_id)
            )
            flash(f"Budget for {category} updated to {amount:,.2f}.", "success")
        else:
            conn.execute(
                "INSERT INTO budgets (user_id, category, amount, month) VALUES (?, ?, ?, ?)",
                (user_id, category, amount, month)
            )
            flash(f"Budget for {category} created successfully.", "success")

        conn.commit()
        return redirect(url_for("budget", month=month))

    # Fetch budgets for selected month
    budget_rows = conn.execute(
        """
        SELECT id, category, amount, month
        FROM budgets
        WHERE user_id = ? AND month = ?
        ORDER BY category
        """,
        (user_id, selected_month)
    ).fetchall()

    budgets_list = []
    total_budget_amount = 0.0
    total_spent_amount = 0.0

    for row in budget_rows:
        spent_row = conn.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS spent
            FROM expenses
            WHERE user_id = ? AND category = ? AND substr(date, 1, 7) = ? AND type = 'expense'
            """,
            (user_id, row["category"], row["month"])
        ).fetchone()

        spent = float(spent_row["spent"] or 0)
        budget_amt = float(row["amount"])
        total_budget_amount += budget_amt
        total_spent_amount += spent

        status_info = calculate_budget_status(budget_amt, spent)
        meta = get_category_meta(row["category"])

        budgets_list.append({
            "id": row["id"],
            "category": row["category"],
            "month": row["month"],
            "amount": budget_amt,
            "spent": spent,
            "remaining": status_info["remaining"],
            "percent": status_info["percent"],
            "status": status_info["status"],
            "level": status_info["level"],
            "badge": status_info["badge"],
            "icon": meta["icon"],
            "color": meta["color"]
        })

    # Available months with budgets
    all_budget_months_rows = conn.execute(
        "SELECT DISTINCT month FROM budgets WHERE user_id = ? ORDER BY month DESC",
        (user_id,)
    ).fetchall()
    available_months = [r["month"] for r in all_budget_months_rows]
    if current_month not in available_months:
        available_months.insert(0, current_month)

    # Categories for suggestions
    cat_rows = conn.execute(
        "SELECT DISTINCT category FROM expenses WHERE user_id = ? ORDER BY category",
        (user_id,)
    ).fetchall()
    categories = [r["category"] for r in cat_rows]

    return render_template(
        "budget.html",
        budgets=budgets_list,
        current_month=current_month,
        selected_month=selected_month,
        available_months=available_months,
        categories=categories,
        total_budget=total_budget_amount,
        total_spent=total_spent_amount,
        total_remaining=total_budget_amount - total_spent_amount
    )


@app.route("/copy-previous-budgets", methods=["POST"])
@login_required
def copy_previous_budgets():
    """Copy budgets from the previous month into the current month."""
    user_id = session["user_id"]
    conn = get_db()
    target_month = request.form.get("target_month", "").strip() or date.today().strftime("%Y-%m")

    # Find the most recent month before target_month
    prev_month_row = conn.execute(
        """
        SELECT DISTINCT month
        FROM budgets
        WHERE user_id = ? AND month < ?
        ORDER BY month DESC
        LIMIT 1
        """,
        (user_id, target_month)
    ).fetchone()

    if not prev_month_row:
        flash("No previous budgets found to copy.", "warning")
        return redirect(url_for("budget", month=target_month))

    prev_month = prev_month_row["month"]
    prev_budgets = conn.execute(
        "SELECT category, amount FROM budgets WHERE user_id = ? AND month = ?",
        (user_id, prev_month)
    ).fetchall()

    copied_count = 0
    for pb in prev_budgets:
        # Check if already exists in target month
        exists = conn.execute(
            "SELECT id FROM budgets WHERE user_id = ? AND category = ? AND month = ?",
            (user_id, pb["category"], target_month)
        ).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO budgets (user_id, category, amount, month) VALUES (?, ?, ?, ?)",
                (user_id, pb["category"], pb["amount"], target_month)
            )
            copied_count += 1

    conn.commit()
    flash(f"Successfully copied {copied_count} budgets from {prev_month} into {target_month}.", "success")
    return redirect(url_for("budget", month=target_month))


@app.route("/delete-budget/<int:budget_id>", methods=["POST"])
@login_required
def delete_budget(budget_id):
    """Delete a budget entry."""
    user_id = session["user_id"]
    conn = get_db()
    month = request.form.get("month", "")

    conn.execute(
        "DELETE FROM budgets WHERE id = ? AND user_id = ?",
        (budget_id, user_id)
    )
    conn.commit()

    flash("Budget deleted successfully.", "info")
    return redirect(url_for("budget", month=month) if month else url_for("budget"))


# ============================================================
# SETTINGS & PROFILE
# ============================================================

@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    """Manage profile, currency preference, and password."""
    user_id = session["user_id"]
    conn = get_db()

    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "profile":
            name = request.form.get("name", "").strip()
            currency = request.form.get("currency", "₹").strip() or "₹"

            if not name:
                flash("Name cannot be empty.", "danger")
                return redirect(url_for("settings"))

            conn.execute(
                "UPDATE users SET name = ?, currency = ? WHERE id = ?",
                (name, currency, user_id)
            )
            conn.commit()
            session["user_name"] = name
            flash("Profile updated successfully.", "success")
            return redirect(url_for("settings"))

        elif action == "password":
            current_pwd = request.form.get("current_password", "")
            new_pwd = request.form.get("new_password", "")
            confirm_pwd = request.form.get("confirm_password", "")

            # Check current password
            stored_pwd = user["password"]
            valid = False
            try:
                valid = check_password_hash(stored_pwd, current_pwd)
            except Exception:
                valid = False

            if not valid and stored_pwd == current_pwd:
                valid = True

            if not valid:
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("settings"))

            if len(new_pwd) < 4:
                flash("New password must be at least 4 characters long.", "danger")
                return redirect(url_for("settings"))

            if new_pwd != confirm_pwd:
                flash("New passwords do not match.", "danger")
                return redirect(url_for("settings"))

            new_hash = generate_password_hash(new_pwd)
            conn.execute("UPDATE users SET password = ? WHERE id = ?", (new_hash, user_id))
            conn.commit()

            flash("Password updated successfully.", "success")
            return redirect(url_for("settings"))

    return render_template("settings.html", user=user)


# ============================================================
# EXPORT DATA (CSV & JSON)
# ============================================================

@app.route("/export/csv")
@login_required
def export_csv():
    """Export transactions to a downloadable CSV file."""
    user_id = session["user_id"]
    conn = get_db()

    rows = conn.execute(
        """
        SELECT date, type, category, description, amount, payment_method, created_at
        FROM expenses
        WHERE user_id = ?
        ORDER BY date DESC, id DESC
        """,
        (user_id,)
    ).fetchall()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Type", "Category", "Description", "Amount", "Payment Method", "Created At"])

    for r in rows:
        writer.writerow([
            r["date"],
            r["type"],
            r["category"],
            r["description"] or "",
            f"{float(r['amount']):.2f}",
            r["payment_method"] or "Cash",
            r["created_at"] or ""
        ])

    csv_data = output.getvalue()
    filename = f"smart_expenses_{date.today().strftime('%Y%m%d')}.csv"

    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@app.route("/export/json")
@login_required
def export_json():
    """Export transactions and budgets to a downloadable JSON file."""
    user_id = session["user_id"]
    conn = get_db()

    expenses = [
        dict(row) for row in conn.execute(
            "SELECT * FROM expenses WHERE user_id = ? ORDER BY date DESC",
            (user_id,)
        ).fetchall()
    ]
    budgets = [
        dict(row) for row in conn.execute(
            "SELECT * FROM budgets WHERE user_id = ? ORDER BY month DESC",
            (user_id,)
        ).fetchall()
    ]

    data = {
        "export_date": datetime.now().isoformat(),
        "user_id": user_id,
        "expenses": expenses,
        "budgets": budgets
    }

    filename = f"smart_expenses_{date.today().strftime('%Y%m%d')}.json"
    return Response(
        json.dumps(data, indent=2, default=str),
        mimetype="application/json",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# ============================================================
# ERROR HANDLERS
# ============================================================

@app.errorhandler(404)
def not_found_error(error):
    return render_template("home.html", error_message="The requested page could not be found."), 404


@app.errorhandler(500)
def internal_error(error):
    return render_template("home.html", error_message="An internal server error occurred."), 500


# ============================================================
# APPLICATION ENTRYPOINT
# ============================================================

if __name__ == "__main__":
    init_db()
    app.run(debug=True)