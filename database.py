import os
import sqlite3

DATABASE_NAME = os.environ.get("DATABASE_PATH", "expense.db")


def get_db_connection(db_path=None):
    """Create and return a configured database connection."""
    target_db = db_path or os.environ.get("DATABASE_PATH", DATABASE_NAME)
    connection = sqlite3.connect(target_db)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON;")
    return connection


def create_tables(db_path=None):
    """Create initial tables if they do not exist."""
    connection = get_db_connection(db_path)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            currency TEXT DEFAULT '₹',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            date TEXT NOT NULL,
            type TEXT DEFAULT 'expense',
            payment_method TEXT DEFAULT 'Cash',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            month TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    connection.commit()
    connection.close()


def run_migrations(db_path=None):
    """
    Safely migrate existing database tables without data loss.
    Adds new columns and indexes if not already present.
    """
    connection = get_db_connection(db_path)

    # 1. Migrate 'users' table
    cursor = connection.execute("PRAGMA table_info(users)")
    user_columns = [row["name"] for row in cursor.fetchall()]

    if "currency" not in user_columns:
        connection.execute("ALTER TABLE users ADD COLUMN currency TEXT DEFAULT '₹'")

    if "created_at" not in user_columns:
        connection.execute("ALTER TABLE users ADD COLUMN created_at TEXT DEFAULT ''")

    # 2. Migrate 'expenses' table
    cursor = connection.execute("PRAGMA table_info(expenses)")
    expense_columns = [row["name"] for row in cursor.fetchall()]

    if "type" not in expense_columns:
        connection.execute("ALTER TABLE expenses ADD COLUMN type TEXT DEFAULT 'expense'")

    if "payment_method" not in expense_columns:
        connection.execute("ALTER TABLE expenses ADD COLUMN payment_method TEXT DEFAULT 'Cash'")

    if "created_at" not in expense_columns:
        connection.execute("ALTER TABLE expenses ADD COLUMN created_at TEXT DEFAULT ''")

    # 3. Migrate 'budgets' table
    cursor = connection.execute("PRAGMA table_info(budgets)")
    budget_columns = [row["name"] for row in cursor.fetchall()]

    if "created_at" not in budget_columns:
        connection.execute("ALTER TABLE budgets ADD COLUMN created_at TEXT DEFAULT ''")

    # 4. Performance Indexes
    connection.execute("CREATE INDEX IF NOT EXISTS idx_expenses_user_date ON expenses(user_id, date)")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_expenses_user_type ON expenses(user_id, type)")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_budgets_user_month ON budgets(user_id, month)")

    connection.commit()
    connection.close()


def init_db(db_path=None):
    """Initialize database tables and apply all migrations."""
    create_tables(db_path)
    run_migrations(db_path)


if __name__ == "__main__":
    init_db()
    print("Database initialized and migrated successfully.")