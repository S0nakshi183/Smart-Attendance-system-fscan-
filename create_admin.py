import getpass
from mysql.connector import Error
from werkzeug.security import generate_password_hash
from database import query

try:
    username = input("Admin username [admin]: ").strip() or "admin"
    password = input("Admin password (min 6 chars): ")
    if len(password) < 6:
        raise SystemExit("Password too short.")
    h = generate_password_hash(password)
    if query("SELECT id FROM users WHERE username=%s", (username,), one=True):
        query("UPDATE users SET password_hash=%s, role='admin' WHERE username=%s", (h, username), commit=True)
        print("Existing user updated to admin with the new password.")
    else:
        query("INSERT INTO users(username,password_hash,role) VALUES(%s,%s,'admin')", (username, h), commit=True)
        print("Admin account created.")
except (Error, RuntimeError) as e:
    print("FAILED:", e)
