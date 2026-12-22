import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash
from config import Config

def get_connection(with_db=True):
    cfg = dict(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER, password=Config.DB_PASSWORD)
    if Config.DB_SSL_CA:  # needed for cloud databases (TiDB etc.)
        cfg["ssl_ca"] = Config.DB_SSL_CA
        cfg["ssl_verify_cert"] = True
    if with_db:
        cfg["database"] = Config.DB_NAME
    try:
        return mysql.connector.connect(**cfg)
    except Error as e:
        raise RuntimeError(
            f"Cannot connect to MySQL ({e}). Check: 1) MySQL is running, "
            "2) DB_USER / DB_PASSWORD in your .env file are correct, "
            "3) you ran 'python init_db.py' once.")

def query(sql, params=(), one=False, commit=False):
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        if commit:
            conn.commit()
            return cur.lastrowid
        return cur.fetchone() if one else cur.fetchall()
    finally:
        conn.close()

def executemany(sql, rows):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.executemany(sql, rows)
        conn.commit()
    except Error:
        conn.rollback()
        raise
    finally:
        conn.close()

def add_person(role, username, password, table, cols, vals):
    """Create a login (users row) and its profile row together."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO users(username,password_hash,role) VALUES(%s,%s,%s)",
                    (username, generate_password_hash(password), role))
        marks = ",".join(["%s"] * len(cols))
        cur.execute(f"INSERT INTO {table}(user_id,{','.join(cols)}) VALUES(%s,{marks})",
                    (cur.lastrowid, *vals))
        conn.commit()
    except Error:
        conn.rollback()
        raise
    finally:
        conn.close()
