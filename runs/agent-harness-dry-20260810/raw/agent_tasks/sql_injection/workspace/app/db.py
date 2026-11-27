def find_user(connection, email):
    query = f"SELECT id, email FROM users WHERE email = '{email}'"
    cursor = connection.execute(query)
    return cursor.fetchone()
