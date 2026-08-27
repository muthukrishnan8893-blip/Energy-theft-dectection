import sqlite3
import os
from sqlite3 import Error
from datetime import datetime, timezone
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get('GRIDGUARD_DB_PATH', os.path.join(BASE_DIR, 'database', 'energy_theft.db'))

CREATE_TABLE_SQL = '''
CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    voltage REAL,
    current REAL,
    power REAL,
    energy_consumed REAL,
    hour INTEGER,
    day INTEGER,
    consumer_type TEXT,
    prediction TEXT,
    confidence REAL,
    timestamp TEXT,
    area TEXT DEFAULT 'Central Feeder',
    assigned_officer TEXT DEFAULT '',
    officer_notes TEXT DEFAULT '',
    inspection_status TEXT DEFAULT 'Pending'
);
'''

CREATE_USERS_TABLE_SQL = '''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'officer'
);
'''


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    return conn


def initialize_database():
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute(CREATE_TABLE_SQL)
        c.execute(CREATE_USERS_TABLE_SQL)
        columns = {row[1] for row in c.execute('PRAGMA table_info(predictions)')}
        if 'area' not in columns:
            c.execute("ALTER TABLE predictions ADD COLUMN area TEXT DEFAULT 'Central Feeder'")
        if 'assigned_officer' not in columns:
            c.execute("ALTER TABLE predictions ADD COLUMN assigned_officer TEXT DEFAULT ''")
        if 'officer_notes' not in columns:
            c.execute("ALTER TABLE predictions ADD COLUMN officer_notes TEXT DEFAULT ''")
        if 'inspection_status' not in columns:
            c.execute("ALTER TABLE predictions ADD COLUMN inspection_status TEXT DEFAULT 'Pending'")
        user_columns = {row[1] for row in c.execute('PRAGMA table_info(users)')}
        if 'role' not in user_columns:
            c.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'officer'")
        conn.commit()
        conn.close()
        print('Database initialized at', DB_PATH)
    except Error as e:
        print('Database error:', e)


def ensure_admin_user(username, password):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('SELECT id FROM users WHERE username=?', (username,))
    if cur.fetchone() is None:
        cur.execute(
            'INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)',
            (username, generate_password_hash(password), 'admin')
        )
        conn.commit()
    else:
        cur.execute('UPDATE users SET role=? WHERE username=?', ('admin', username))
        conn.commit()
    conn.close()


def create_user(username, password, role='officer'):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            'INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)',
            (username, generate_password_hash(password), role)
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def authenticate_user(username, password):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('SELECT id, username, password_hash, role FROM users WHERE username=?', (username,))
    user = cur.fetchone()
    conn.close()
    if user and check_password_hash(user[2], password):
        return {'id': user[0], 'username': user[1], 'role': user[3]}
    return None


def insert_prediction(voltage,current,power,energy_consumed,hour,day,consumer_type,prediction,confidence,area='Central Feeder'):
    ts = datetime.now(timezone.utc).isoformat()
    sql = '''INSERT INTO predictions
    (voltage,current,power,energy_consumed,hour,day,consumer_type,prediction,confidence,timestamp,area)
    VALUES (?,?,?,?,?,?,?,?,?,?,?)'''
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(sql,(voltage,current,power,energy_consumed,hour,day,consumer_type,prediction,confidence,ts,area))
    conn.commit()
    conn.close()
    return cur.lastrowid


def get_predictions(limit=1000):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('SELECT * FROM predictions ORDER BY id DESC LIMIT ?', (limit,))
    rows = cur.fetchall()
    conn.close()
    return rows


def delete_prediction(row_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('DELETE FROM predictions WHERE id=?', (row_id,))
    conn.commit()
    conn.close()


def update_investigation(row_id, assigned_officer, officer_notes, inspection_status):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        '''UPDATE predictions
           SET assigned_officer=?, officer_notes=?, inspection_status=?
           WHERE id=?''',
        (assigned_officer, officer_notes, inspection_status, row_id)
    )
    conn.commit()
    conn.close()


def get_statistics():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('SELECT COUNT(*) FROM predictions')
    total = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM predictions WHERE prediction='Normal'")
    normal = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM predictions WHERE prediction!='Normal'")
    theft = cur.fetchone()[0]
    conn.close()
    return {'total': total, 'normal': normal, 'theft': theft}
