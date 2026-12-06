import sqlite3


DB_NAME = "Synthetic_users.db"


def initialize_database(db_name=DB_NAME):
    """Create the Users table if it does not already exist."""
    with sqlite3.connect(db_name) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS Users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                question TEXT,
                answer TEXT,
                rating INTEGER
            )
        """)


def save_evaluations(evaluations, db_name=DB_NAME):
    """Save evaluation rows as (question, answer, rating) tuples."""
    with sqlite3.connect(db_name) as conn:
        conn.executemany("""
            INSERT INTO Users (question, answer, rating)
            VALUES (?, ?, ?)
        """, evaluations)


def get_rating_summary(db_name=DB_NAME):
    """Return the average rating and number of responses."""
    with sqlite3.connect(db_name) as conn:
        row = conn.execute("""
            SELECT AVG(rating), COUNT(user_id)
            FROM Users
        """).fetchone()

    return {
        "average_rating": row[0],
        "total_responses": row[1]
    }