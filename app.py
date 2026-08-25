from flask import (
    Flask,
    render_template,
    request,
    session,
    redirect,
    url_for,
    flash
)

import sqlite3
from datetime import date
from functools import wraps


app = Flask(__name__)

app.secret_key = "smart-expense-manager-secret-key"

DATABASE = "expense.db"


# ============================================================
# DATABASE
# ============================================================

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():

    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            date TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            month TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()

    print("Database tables created successfully")


# ============================================================
# LOGIN REQUIRED
# ============================================================

def login_required(func):

    @wraps(func)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            return redirect(url_for("login"))

        return func(*args, **kwargs)

    return wrapper


# ============================================================
# HOME / LANDING PAGE
# ============================================================

@app.route("/")
def home():

    return render_template("home.html")


# ============================================================
# REGISTER
# ============================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not name or not email or not password:

            flash("All fields are required.")

            return redirect(url_for("register"))

        conn = get_db()

        existing_user = conn.execute(
            """
            SELECT id
            FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()

        if existing_user:

            conn.close()

            flash("An account with this email already exists.")

            return redirect(url_for("login"))

        conn.execute(
            """
            INSERT INTO users
            (name, email, password)
            VALUES (?, ?, ?)
            """,
            (name, email, password)
        )

        conn.commit()
        conn.close()

        flash("Registration successful. Please login.")

        return redirect(url_for("login"))

    return render_template("register.html")


# ============================================================
# LOGIN
# ============================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        conn = get_db()

        user = conn.execute(
            """
            SELECT *
            FROM users
            WHERE email = ?
            AND password = ?
            """,
            (email, password)
        ).fetchone()

        conn.close()

        if user:

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")


# ============================================================
# LOGOUT
# ============================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("home"))


# ============================================================
# DASHBOARD
# ============================================================

@app.route("/dashboard")
@login_required
def dashboard():

    user_id = session["user_id"]

    selected_category = request.args.get(
        "category",
        ""
    ).strip()

    selected_month = request.args.get(
        "month",
        ""
    ).strip()


    conn = get_db()


    # --------------------------------------------------------
    # CATEGORIES
    # --------------------------------------------------------

    category_rows = conn.execute(
        """
        SELECT DISTINCT category
        FROM expenses
        WHERE user_id = ?
        ORDER BY category
        """,
        (user_id,)
    ).fetchall()

    categories = [
        row["category"]
        for row in category_rows
    ]


    # --------------------------------------------------------
    # MONTHS
    # --------------------------------------------------------

    month_rows = conn.execute(
        """
        SELECT DISTINCT substr(date, 1, 7) AS month
        FROM expenses
        WHERE user_id = ?
        ORDER BY month DESC
        """,
        (user_id,)
    ).fetchall()

    months = [
        row["month"]
        for row in month_rows
    ]


    # --------------------------------------------------------
    # EXPENSE FILTER
    # --------------------------------------------------------

    query = """
        SELECT *
        FROM expenses
        WHERE user_id = ?
    """

    params = [user_id]


    if selected_category:

        query += """
            AND category = ?
        """

        params.append(selected_category)


    if selected_month:

        query += """
            AND substr(date, 1, 7) = ?
        """

        params.append(selected_month)


    query += """
        ORDER BY date DESC, id DESC
    """


    expenses = conn.execute(
        query,
        params
    ).fetchall()


    # --------------------------------------------------------
    # TOTAL SPENT
    # --------------------------------------------------------

    total_spent_row = conn.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ?
        """,
        (user_id,)
    ).fetchone()

    total_spent = float(
        total_spent_row["total"] or 0
    )


    # --------------------------------------------------------
    # TOTAL EXPENSES
    # --------------------------------------------------------

    total_expenses_row = conn.execute(
        """
        SELECT COUNT(*) AS total
        FROM expenses
        WHERE user_id = ?
        """,
        (user_id,)
    ).fetchone()

    total_expenses = int(
        total_expenses_row["total"] or 0
    )


    # --------------------------------------------------------
    # CATEGORY COUNT
    # --------------------------------------------------------

    category_count_row = conn.execute(
        """
        SELECT COUNT(DISTINCT category) AS total
        FROM expenses
        WHERE user_id = ?
        """,
        (user_id,)
    ).fetchone()

    category_count = int(
        category_count_row["total"] or 0
    )


    # --------------------------------------------------------
    # TOTAL BUDGET
    # --------------------------------------------------------

    total_budget_row = conn.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM budgets
        WHERE user_id = ?
        """,
        (user_id,)
    ).fetchone()

    total_budget = float(
        total_budget_row["total"] or 0
    )


    remaining_budget = (
        total_budget - total_spent
    )


    # --------------------------------------------------------
    # CATEGORY ANALYSIS
    # --------------------------------------------------------

    category_analysis_rows = conn.execute(
        """
        SELECT
            category,
            COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ?
        GROUP BY category
        ORDER BY total DESC
        """,
        (user_id,)
    ).fetchall()


    category_analysis = []

    for row in category_analysis_rows:

        category_analysis.append({
            "category": row["category"],
            "total": float(row["total"] or 0)
        })


    # --------------------------------------------------------
    # MONTHLY ANALYSIS
    # --------------------------------------------------------

    monthly_analysis_rows = conn.execute(
        """
        SELECT
            substr(date, 1, 7) AS month,
            COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ?
        GROUP BY substr(date, 1, 7)
        ORDER BY month DESC
        """,
        (user_id,)
    ).fetchall()


    monthly_analysis = []

    for row in monthly_analysis_rows:

        monthly_analysis.append({
            "month": row["month"],
            "total": float(row["total"] or 0)
        })


    # --------------------------------------------------------
    # CATEGORY CHART
    # --------------------------------------------------------

    category_labels = [
        item["category"]
        for item in category_analysis
    ]

    category_values = [
        item["total"]
        for item in category_analysis
    ]


    # --------------------------------------------------------
    # MONTHLY CHART
    # --------------------------------------------------------

    monthly_analysis_reversed = list(
        reversed(monthly_analysis)
    )


    monthly_labels = [
        item["month"]
        for item in monthly_analysis_reversed
    ]

    monthly_values = [
        item["total"]
        for item in monthly_analysis_reversed
    ]


    # --------------------------------------------------------
    # BUDGET ANALYSIS
    # --------------------------------------------------------

    budget_rows = conn.execute(
        """
        SELECT
            id,
            category,
            amount,
            month
        FROM budgets
        WHERE user_id = ?
        ORDER BY month DESC, category
        """,
        (user_id,)
    ).fetchall()


    budget_analysis = []


    for budget in budget_rows:

        spent_row = conn.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS spent
            FROM expenses
            WHERE user_id = ?
            AND category = ?
            AND substr(date, 1, 7) = ?
            """,
            (
                user_id,
                budget["category"],
                budget["month"]
            )
        ).fetchone()


        spent = float(
            spent_row["spent"] or 0
        )

        budget_amount = float(
            budget["amount"] or 0
        )

        remaining = (
            budget_amount - spent
        )


        if remaining > 0:

            status = "✅ Safe"

        elif remaining == 0:

            status = "🟠 Fully Used"

        else:

            status = "🔴 Exceeded"


        budget_analysis.append({

            "id": budget["id"],

            "month": budget["month"],

            "category": budget["category"],

            "budget": budget_amount,

            "spent": spent,

            "remaining": remaining,

            "status": status
        })


    conn.close()


    # --------------------------------------------------------
    # RENDER
    # --------------------------------------------------------

    return render_template(

        "dashboard.html",

        user_name=session.get(
            "user_name",
            "User"
        ),

        expenses=expenses,

        categories=categories,

        months=months,

        selected_category=selected_category,

        selected_month=selected_month,

        total_spent=total_spent,

        total_budget=total_budget,

        remaining_budget=remaining_budget,

        total_expenses=total_expenses,

        category_count=category_count,

        budget_analysis=budget_analysis,

        category_analysis=category_analysis,

        monthly_analysis=monthly_analysis,

        category_labels=category_labels,

        category_values=category_values,

        monthly_labels=monthly_labels,

        monthly_values=monthly_values
    )


# ============================================================
# ADD EXPENSE
# ============================================================

@app.route(
    "/add-expense",
    methods=["GET", "POST"]
)
@login_required
def add_expense():

    if request.method == "POST":

        category = request.form.get(
            "category",
            ""
        ).strip()

        description = request.form.get(
            "description",
            ""
        ).strip()

        amount_text = request.form.get(
            "amount",
            ""
        ).strip()

        expense_date = request.form.get(
            "date",
            ""
        ).strip()


        if not category or not amount_text:

            flash(
                "Category and amount are required."
            )

            return redirect(
                url_for("add_expense")
            )


        try:

            amount = float(amount_text)

        except ValueError:

            flash(
                "Amount must be a valid number."
            )

            return redirect(
                url_for("add_expense")
            )


        if amount <= 0:

            flash(
                "Amount must be greater than zero."
            )

            return redirect(
                url_for("add_expense")
            )


        if not expense_date:

            expense_date = str(date.today())


        conn = get_db()

        conn.execute(
            """
            INSERT INTO expenses
            (
                user_id,
                amount,
                category,
                description,
                date
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                session["user_id"],
                amount,
                category,
                description,
                expense_date
            )
        )

        conn.commit()
        conn.close()


        flash(
            "Expense added successfully."
        )

        return redirect(
            url_for("dashboard")
        )


    return render_template(
        "add_expense.html",
        today=str(date.today())
    )


# ============================================================
# EDIT EXPENSE
# ============================================================

@app.route(
    "/edit-expense/<int:expense_id>",
    methods=["GET", "POST"]
)
@login_required
def edit_expense(expense_id):

    conn = get_db()


    expense = conn.execute(
        """
        SELECT *
        FROM expenses
        WHERE id = ?
        AND user_id = ?
        """,
        (
            expense_id,
            session["user_id"]
        )
    ).fetchone()


    if expense is None:

        conn.close()

        return "Expense not found", 404


    if request.method == "POST":

        category = request.form.get(
            "category",
            ""
        ).strip()

        description = request.form.get(
            "description",
            ""
        ).strip()

        amount_text = request.form.get(
            "amount",
            ""
        ).strip()

        expense_date = request.form.get(
            "date",
            ""
        ).strip()


        try:

            amount = float(amount_text)

        except ValueError:

            conn.close()

            flash(
                "Amount must be a valid number."
            )

            return redirect(
                url_for(
                    "edit_expense",
                    expense_id=expense_id
                )
            )


        if amount <= 0:

            conn.close()

            flash(
                "Amount must be greater than zero."
            )

            return redirect(
                url_for(
                    "edit_expense",
                    expense_id=expense_id
                )
            )


        conn.execute(
            """
            UPDATE expenses

            SET
                amount = ?,
                category = ?,
                description = ?,
                date = ?

            WHERE id = ?
            AND user_id = ?
            """,
            (
                amount,
                category,
                description,
                expense_date,
                expense_id,
                session["user_id"]
            )
        )


        conn.commit()
        conn.close()


        flash(
            "Expense updated successfully."
        )

        return redirect(
            url_for("dashboard")
        )


    conn.close()


    return render_template(
        "edit_expense.html",
        expense=expense
    )


# ============================================================
# DELETE EXPENSE
# ============================================================

@app.route(
    "/delete-expense/<int:expense_id>",
    methods=["POST"]
)
@login_required
def delete_expense(expense_id):

    conn = get_db()


    conn.execute(
        """
        DELETE FROM expenses
        WHERE id = ?
        AND user_id = ?
        """,
        (
            expense_id,
            session["user_id"]
        )
    )


    conn.commit()
    conn.close()


    flash(
        "Expense deleted successfully."
    )

    return redirect(
        url_for("dashboard")
    )


# ============================================================
# BUDGET PAGE
# ============================================================

@app.route(
    "/budget",
    methods=["GET", "POST"]
)
@login_required
def budget():

    user_id = session["user_id"]


    if request.method == "POST":

        category = request.form.get(
            "category",
            ""
        ).strip()

        amount_text = request.form.get(
            "amount",
            ""
        ).strip()

        month = request.form.get(
            "month",
            ""
        ).strip()


        if not category or not amount_text or not month:

            flash(
                "All budget fields are required."
            )

            return redirect(
                url_for("budget")
            )


        try:

            amount = float(amount_text)

        except ValueError:

            flash(
                "Budget amount must be a valid number."
            )

            return redirect(
                url_for("budget")
            )


        if amount <= 0:

            flash(
                "Budget amount must be greater than zero."
            )

            return redirect(
                url_for("budget")
            )


        conn = get_db()


        # Check if same category/month already exists

        existing = conn.execute(
            """
            SELECT id
            FROM budgets
            WHERE user_id = ?
            AND category = ?
            AND month = ?
            """,
            (
                user_id,
                category,
                month
            )
        ).fetchone()


        if existing:

            conn.execute(
                """
                UPDATE budgets

                SET amount = ?

                WHERE id = ?
                AND user_id = ?
                """,
                (
                    amount,
                    existing["id"],
                    user_id
                )
            )

        else:

            conn.execute(
                """
                INSERT INTO budgets
                (
                    user_id,
                    category,
                    amount,
                    month
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    user_id,
                    category,
                    amount,
                    month
                )
            )


        conn.commit()
        conn.close()


        flash(
            "Budget saved successfully."
        )

        return redirect(
            url_for("budget")
        )


    # --------------------------------------------------------
    # GET BUDGETS
    # --------------------------------------------------------

    conn = get_db()


    budget_rows = conn.execute(
        """
        SELECT
            id,
            category,
            amount,
            month

        FROM budgets

        WHERE user_id = ?

        ORDER BY month DESC, category
        """,
        (user_id,)
    ).fetchall()


    budgets = []


    for row in budget_rows:

        spent_row = conn.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS spent

            FROM expenses

            WHERE user_id = ?

            AND category = ?

            AND substr(date, 1, 7) = ?
            """,
            (
                user_id,
                row["category"],
                row["month"]
            )
        ).fetchone()


        spent = float(
            spent_row["spent"] or 0
        )

        budget_amount = float(
            row["amount"] or 0
        )

        remaining = (
            budget_amount - spent
        )


        if remaining > 0:

            status = "✅ Safe"

        elif remaining == 0:

            status = "🟠 Fully Used"

        else:

            status = "🔴 Exceeded"


        budgets.append({

            "id": row["id"],

            "category": row["category"],

            "amount": budget_amount,

            "month": row["month"],

            "spent": spent,

            "remaining": remaining,

            "status": status
        })


    conn.close()


    current_month = date.today().strftime(
        "%Y-%m"
    )


    return render_template(

        "budget.html",

        budgets=budgets,

        current_month=current_month
    )


# ============================================================
# DELETE BUDGET
# ============================================================

@app.route(
    "/delete-budget/<int:budget_id>",
    methods=["POST"]
)
@login_required
def delete_budget(budget_id):

    conn = get_db()


    conn.execute(
        """
        DELETE FROM budgets

        WHERE id = ?

        AND user_id = ?
        """,
        (
            budget_id,
            session["user_id"]
        )
    )


    conn.commit()
    conn.close()


    flash(
        "Budget deleted successfully."
    )

    return redirect(
        url_for("budget")
    )


# ============================================================
# RUN APPLICATION
# ============================================================

if __name__ == "__main__":

    create_tables()

    app.run(
        debug=True
    )