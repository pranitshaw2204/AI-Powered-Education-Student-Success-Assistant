import sqlite3
import uuid
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "feedback.db")

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

try:
    c.execute("ALTER TABLE advisor_feedback RENAME TO old_feedback")
    
    c.execute("""
        CREATE TABLE advisor_feedback (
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
    
    c.execute("SELECT * FROM old_feedback")
    rows = c.fetchall()
    
    for row in rows:
        # row[0] is old integer id
        new_id = uuid.uuid4().hex
        c.execute("""
            INSERT INTO advisor_feedback 
            (id, student_id, course, risk_level, recommended_intervention, rating, comments, student_reply, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (new_id, row[1], row[2], row[3], row[4], row[5], row[6], row[7], row[8]))
        
    c.execute("DROP TABLE old_feedback")
    conn.commit()
    print("Migration successful.")
except Exception as e:
    print(f"Error during migration: {e}")
    conn.rollback()
finally:
    conn.close()
