import sqlite3


DATABASE_NAME = "expense.db"


def get_db_connection():

    connection = sqlite3.connect(
        DATABASE_NAME
    )

    connection.row_factory = sqlite3.Row

    return connection


def create_tables():

    connection = get_db_connection()


    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS users (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            name TEXT NOT NULL,

            email TEXT NOT NULL UNIQUE,

            password TEXT NOT NULL

        )
        """
    )


    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS expenses (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER NOT NULL,

            amount REAL NOT NULL,

            category TEXT NOT NULL,

            description TEXT,

            date TEXT NOT NULL,

            FOREIGN KEY (user_id)
                REFERENCES users(id)

        )
        """
    )


    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS budgets (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER NOT NULL,

            category TEXT NOT NULL,

            amount REAL NOT NULL,

            month TEXT NOT NULL,

            FOREIGN KEY (user_id)
                REFERENCES users(id)

        )
        """
    )


    connection.commit()

    connection.close()

    print(
        "Database tables created successfully"
    )


if __name__ == "__main__":

    create_tables()