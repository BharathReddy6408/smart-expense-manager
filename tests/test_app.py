import json
import os
import tempfile
import unittest
from datetime import date

# Configure test database environment before importing app
temp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
temp_db_path = temp_db.name
temp_db.close()

os.environ["DATABASE_PATH"] = temp_db_path
os.environ["SECRET_KEY"] = "test-secret-key-12345"

from app import app
from database import init_db, get_db_connection
from analytics import calculate_budget_status, calculate_monthly_forecast, generate_smart_insights


class SmartExpenseManagerTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        cls.db_path = temp_db_path
        init_db(cls.db_path)

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.db_path):
            try:
                os.remove(cls.db_path)
            except Exception:
                pass

    def setUp(self):
        self.client = app.test_client()
        # Clean database tables before each test
        conn = get_db_connection(self.db_path)
        conn.execute("DELETE FROM expenses")
        conn.execute("DELETE FROM budgets")
        conn.execute("DELETE FROM users")
        conn.commit()
        conn.close()

    def register_user(self, name="Test User", email="test@example.com", password="password123", currency="₹"):
        return self.client.post("/register", data={
            "name": name,
            "email": email,
            "password": password,
            "currency": currency
        }, follow_redirects=True)

    def login_user(self, email="test@example.com", password="password123"):
        return self.client.post("/login", data={
            "email": email,
            "password": password
        }, follow_redirects=True)

    # --------------------------------------------------------
    # TESTS
    # --------------------------------------------------------

    def test_home_page(self):
        """Landing page should load successfully with 200 OK."""
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Smart", response.data)

    def test_registration_and_password_hashing(self):
        """User registration stores securely hashed passwords."""
        res = self.register_user(name="Alice", email="alice@test.com", password="securepassword")
        self.assertEqual(res.status_code, 200)

        conn = get_db_connection(self.db_path)
        user = conn.execute("SELECT * FROM users WHERE email = 'alice@test.com'").fetchone()
        conn.close()

        self.assertIsNotNone(user)
        self.assertEqual(user["name"], "Alice")
        self.assertNotEqual(user["password"], "securepassword")
        self.assertTrue(user["password"].startswith("pbkdf2:") or user["password"].startswith("scrypt:"))

    def test_login_success_and_logout(self):
        """Valid login sets session and logout clears session."""
        self.register_user(email="bob@test.com", password="mypassword")
        res = self.login_user(email="bob@test.com", password="mypassword")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Welcome", res.data)

        # Logout
        logout_res = self.client.get("/logout", follow_redirects=True)
        self.assertEqual(logout_res.status_code, 200)

    def test_legacy_plaintext_password_auto_upgrade(self):
        """Legacy plaintext passwords must authenticate and auto-upgrade to hash in DB."""
        conn = get_db_connection(self.db_path)
        conn.execute(
            "INSERT INTO users (name, email, password, currency) VALUES (?, ?, ?, ?)",
            ("Legacy User", "legacy@test.com", "plain123", "₹")
        )
        conn.commit()
        conn.close()

        # Login with plaintext password
        res = self.login_user(email="legacy@test.com", password="plain123")
        self.assertEqual(res.status_code, 200)

        # Check DB: password must now be hashed!
        conn = get_db_connection(self.db_path)
        updated_user = conn.execute("SELECT password FROM users WHERE email = 'legacy@test.com'").fetchone()
        conn.close()

        self.assertNotEqual(updated_user["password"], "plain123")
        self.assertTrue(updated_user["password"].startswith("pbkdf2:") or updated_user["password"].startswith("scrypt:"))

    def test_expense_and_income_tracking(self):
        """Adding expenses and income updates totals, net balance, and savings rate."""
        self.register_user(email="carol@test.com", password="password")
        self.login_user(email="carol@test.com", password="password")

        today_str = str(date.today())

        # 1. Add Income
        self.client.post("/add-expense", data={
            "type": "income",
            "category": "Salary",
            "amount": "50000",
            "date": today_str,
            "payment_method": "Net Banking",
            "description": "Monthly pay"
        }, follow_redirects=True)

        # 2. Add Expense
        self.client.post("/add-expense", data={
            "type": "expense",
            "category": "Food",
            "amount": "10000",
            "date": today_str,
            "payment_method": "UPI",
            "description": "Restaurants and groceries"
        }, follow_redirects=True)

        dash_res = self.client.get("/dashboard")
        self.assertEqual(dash_res.status_code, 200)
        self.assertIn(b"50000.00", dash_res.data)
        self.assertIn(b"10000.00", dash_res.data)
        self.assertIn(b"40000.00", dash_res.data) # Net balance
        self.assertIn(b"80.0%", dash_res.data)   # Savings rate = 80.0%

    def test_edit_and_delete_transaction(self):
        """Transaction can be edited and deleted by its owner."""
        self.register_user(email="dave@test.com", password="password")
        self.login_user(email="dave@test.com", password="password")

        # Create
        self.client.post("/add-expense", data={
            "type": "expense",
            "category": "Travel",
            "amount": "1500",
            "date": str(date.today()),
            "payment_method": "Cash",
            "description": "Train ticket"
        }, follow_redirects=True)

        conn = get_db_connection(self.db_path)
        tx = conn.execute("SELECT id FROM expenses WHERE category = 'Travel'").fetchone()
        conn.close()
        tx_id = tx["id"]

        # Edit
        self.client.post(f"/edit-expense/{tx_id}", data={
            "type": "expense",
            "category": "Transport",
            "amount": "1800",
            "date": str(date.today()),
            "payment_method": "UPI",
            "description": "Updated flight ticket"
        }, follow_redirects=True)

        conn = get_db_connection(self.db_path)
        edited_tx = conn.execute("SELECT * FROM expenses WHERE id = ?", (tx_id,)).fetchone()
        conn.close()
        self.assertEqual(edited_tx["category"], "Transport")
        self.assertEqual(float(edited_tx["amount"]), 1800.0)

        # Delete
        self.client.post(f"/delete-expense/{tx_id}", follow_redirects=True)
        conn = get_db_connection(self.db_path)
        deleted_tx = conn.execute("SELECT * FROM expenses WHERE id = ?", (tx_id,)).fetchone()
        conn.close()
        self.assertIsNone(deleted_tx)

    def test_budget_management_and_status(self):
        """Budgets track utilization and display exceeded status when spending goes over."""
        self.register_user(email="eve@test.com", password="password")
        self.login_user(email="eve@test.com", password="password")

        month_str = date.today().strftime("%Y-%m")

        # Create Budget of 5,000 for Food
        self.client.post("/budget", data={
            "category": "Food",
            "amount": "5000",
            "month": month_str
        }, follow_redirects=True)

        # Add Expense of 6,000 in Food (Exceeds budget!)
        self.client.post("/add-expense", data={
            "type": "expense",
            "category": "Food",
            "amount": "6000",
            "date": str(date.today()),
            "payment_method": "UPI",
            "description": "Party dining"
        }, follow_redirects=True)

        res = self.client.get(f"/budget?month={month_str}")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Exceeded", res.data)

    def test_copy_previous_budgets(self):
        """User can copy previous month budgets into active month."""
        self.register_user(email="frank@test.com", password="password")
        self.login_user(email="frank@test.com", password="password")

        conn = get_db_connection(self.db_path)
        user = conn.execute("SELECT id FROM users WHERE email = 'frank@test.com'").fetchone()
        user_id = user["id"]

        # Insert budget for 2026-01
        conn.execute(
            "INSERT INTO budgets (user_id, category, amount, month) VALUES (?, ?, ?, ?)",
            (user_id, "Shopping", 8000, "2026-01")
        )
        conn.commit()
        conn.close()

        # Copy to 2026-02
        res = self.client.post("/copy-previous-budgets", data={"target_month": "2026-02"}, follow_redirects=True)
        self.assertEqual(res.status_code, 200)

        conn = get_db_connection(self.db_path)
        copied = conn.execute("SELECT * FROM budgets WHERE user_id = ? AND month = '2026-02'", (user_id,)).fetchone()
        conn.close()
        self.assertIsNotNone(copied)
        self.assertEqual(copied["category"], "Shopping")
        self.assertEqual(float(copied["amount"]), 8000.0)

    def test_export_csv_and_json(self):
        """CSV and JSON export endpoints produce valid downloadable files."""
        self.register_user(email="grace@test.com", password="password")
        self.login_user(email="grace@test.com", password="password")

        self.client.post("/add-expense", data={
            "type": "expense",
            "category": "Utilities",
            "amount": "2500",
            "date": "2026-03-15",
            "payment_method": "Net Banking",
            "description": "Electricity bill"
        }, follow_redirects=True)

        # Test CSV export
        csv_res = self.client.get("/export/csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertEqual(csv_res.mimetype, "text/csv")
        self.assertIn(b"Electricity bill", csv_res.data)
        self.assertIn(b"2500.00", csv_res.data)

        # Test JSON export
        json_res = self.client.get("/export/json")
        self.assertEqual(json_res.status_code, 200)
        self.assertEqual(json_res.mimetype, "application/json")
        data = json.loads(json_res.data.decode("utf-8"))
        self.assertIn("expenses", data)
        self.assertEqual(len(data["expenses"]), 1)
        self.assertEqual(data["expenses"][0]["category"], "Utilities")

    def test_settings_profile_and_password(self):
        """User can update display name, currency symbol, and password."""
        self.register_user(name="Old Name", email="helen@test.com", password="oldpassword", currency="₹")
        self.login_user(email="helen@test.com", password="oldpassword")

        # 1. Update profile
        self.client.post("/settings", data={
            "action": "profile",
            "name": "New Name",
            "currency": "$"
        }, follow_redirects=True)

        conn = get_db_connection(self.db_path)
        user = conn.execute("SELECT * FROM users WHERE email = 'helen@test.com'").fetchone()
        conn.close()
        self.assertEqual(user["name"], "New Name")
        self.assertEqual(user["currency"], "$")

        # 2. Update password
        self.client.post("/settings", data={
            "action": "password",
            "current_password": "oldpassword",
            "new_password": "newpassword123",
            "confirm_password": "newpassword123"
        }, follow_redirects=True)

        # Verify login with new password works
        self.client.get("/logout")
        res = self.login_user(email="helen@test.com", password="newpassword123")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Welcome", res.data)

    def test_analytics_functions(self):
        """Unit test pure analytics functions in analytics.py."""
        # 1. Budget status
        status_safe = calculate_budget_status(10000, 4000)
        self.assertEqual(status_safe["status"], "Safe")
        self.assertEqual(status_safe["remaining"], 6000.0)

        status_exceeded = calculate_budget_status(5000, 6000)
        self.assertEqual(status_exceeded["status"], "Exceeded")

        # 2. Monthly forecast
        forecast = calculate_monthly_forecast(3000, target_date=date(2026, 4, 10))
        self.assertEqual(forecast["days_elapsed"], 10)
        self.assertEqual(forecast["daily_burn_rate"], 300.0)
        self.assertEqual(forecast["projected_total"], 9000.0) # 300 * 30 days

        # 3. Insights generation
        insights = generate_smart_insights(
            total_income=100000,
            total_spent=30000,
            total_budget=40000,
            budget_analysis=[],
            top_category={"category": "Food", "total": 15000},
            forecast=forecast,
            currency="₹"
        )
        self.assertTrue(len(insights) >= 2)


if __name__ == "__main__":
    unittest.main()
