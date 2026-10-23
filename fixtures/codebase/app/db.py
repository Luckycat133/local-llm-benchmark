import sqlite3


def find_user_by_email(connection: sqlite3.Connection, email: str):
    query = f"SELECT email, marketing_enabled FROM users WHERE email = '{email}'"
    return connection.execute(query).fetchone()

