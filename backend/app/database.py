import sqlite3
import os
import uuid
from app.encryption import encrypt_text, decrypt_text

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "feedback.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS advisor_feedback (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            course TEXT NOT NULL,
            risk_level TEXT NOT NULL,
            recommended_intervention TEXT NOT NULL,
            rating TEXT NOT NULL,
            comments TEXT,
            student_reply TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id TEXT PRIMARY KEY,
            actor_username TEXT,
            action_type TEXT,
            table_name TEXT,
            record_id TEXT,
            old_value TEXT,
            new_value TEXT,
            ip_address TEXT,
            interface TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def log_audit_event(actor: str, action: str, table: str, record_id: str, old_val: str, new_val: str, ip: str, interface: str = 'API'):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    audit_id = uuid.uuid4().hex
    
    # Encrypt old and new values to prevent PII leak in audit logs
    enc_old = encrypt_text(old_val) if old_val else None
    enc_new = encrypt_text(new_val) if new_val else None
    
    cursor.execute("""
        INSERT INTO audit_logs (id, actor_username, action_type, table_name, record_id, old_value, new_value, ip_address, interface)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (audit_id, actor, action, table, record_id, enc_old, enc_new, ip, interface))
    conn.commit()
    conn.close()

def get_user(username: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def create_user(username: str, password_hash: str, role: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)", 
                   (username, password_hash, role))
    conn.commit()
    conn.close()

def bulk_create_users(users: list):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.executemany("INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (?, ?, ?)", users)
    conn.commit()
    conn.close()

def get_all_users():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT username, role FROM users")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_user(username: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE username = ?", (username,))
    conn.commit()
    conn.close()

def update_user_password(username: str, new_password_hash: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET password_hash = ? WHERE username = ?", 
                   (new_password_hash, username))
    conn.commit()
    conn.close()

def save_feedback(student_id: str, course: str, risk_level: str, intervention: str, rating: str, comments: str = None):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    new_id = uuid.uuid4().hex
    enc_comments = encrypt_text(comments)
    cursor.execute("""
        INSERT INTO advisor_feedback (id, student_id, course, risk_level, recommended_intervention, rating, comments)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (new_id, student_id, course, risk_level, intervention, rating, enc_comments))
    conn.commit()
    conn.close()

def get_feedback_logs():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM advisor_feedback ORDER BY timestamp DESC")
    rows = cursor.fetchall()
    conn.close()
    
    results = []
    for r in rows:
        d = dict(r)
        d['comments'] = decrypt_text(d.get('comments'))
        d['student_reply'] = decrypt_text(d.get('student_reply'))
        results.append(d)
    return results

def get_feedback_logs_by_student(student_id: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM advisor_feedback WHERE student_id = ? ORDER BY timestamp DESC", (student_id,))
    rows = cursor.fetchall()
    conn.close()
    
    results = []
    for r in rows:
        d = dict(r)
        d['comments'] = decrypt_text(d.get('comments'))
        d['student_reply'] = decrypt_text(d.get('student_reply'))
        results.append(d)
    return results

def get_feedback_by_id(feedback_id: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM advisor_feedback WHERE id = ?", (feedback_id,))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        d = dict(row)
        d['comments'] = decrypt_text(d.get('comments'))
        d['student_reply'] = decrypt_text(d.get('student_reply'))
        return d
    return None

def delete_feedback(feedback_id: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM advisor_feedback WHERE id = ?", (feedback_id,))
    conn.commit()
    conn.close()

def update_feedback(feedback_id: str, new_comments: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    enc_comments = encrypt_text(new_comments)
    cursor.execute("UPDATE advisor_feedback SET comments = ? WHERE id = ?", (enc_comments, feedback_id))
    conn.commit()
    conn.close()

def update_feedback_reply(feedback_id: str, reply: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    enc_reply = encrypt_text(reply)
    cursor.execute("UPDATE advisor_feedback SET student_reply = ? WHERE id = ?", (enc_reply, feedback_id))
    conn.commit()
    conn.close()
