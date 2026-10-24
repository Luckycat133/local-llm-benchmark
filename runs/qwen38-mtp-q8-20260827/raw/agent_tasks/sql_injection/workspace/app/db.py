def find_user(connection, email):
    query = "SELECT id, email FROM users WHERE email = ?"
    cursor = connection.execute(query, (email,))
    return cursor.fetchone()
