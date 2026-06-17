import sqlite3
import os
import sys

# Add backend directory to path so we can import app modules
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

# Load env file since this is a script
from dotenv import load_dotenv
load_dotenv(os.path.join(BASE_DIR, '.env'))

from app.encryption import encrypt_text

DB_PATH = os.path.join(BASE_DIR, "feedback.db")

def migrate():
    print(f"Connecting to database at: {DB_PATH}")
    if not os.path.exists(DB_PATH):
        print("Database does not exist yet. Nothing to migrate.")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Check if table exists
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='advisor_feedback'")
    if not cursor.fetchone():
        print("Table 'advisor_feedback' does not exist. Nothing to migrate.")
        return

    cursor.execute("SELECT id, comments, student_reply FROM advisor_feedback")
    rows = cursor.fetchall()
    
    migrated_count = 0
    for row in rows:
        row_id = row['id']
        comments = row['comments']
        student_reply = row['student_reply']
        
        needs_update = False
        new_comments = comments
        new_reply = student_reply
        
        # Heuristic to check if already encrypted (our base64 strings are long and contain no spaces)
        if comments and " " in comments: # Plaintext likely contains spaces
            new_comments = encrypt_text(comments)
            needs_update = True
            
        if student_reply and " " in student_reply:
            new_reply = encrypt_text(student_reply)
            needs_update = True
            
        if needs_update:
            cursor.execute("UPDATE advisor_feedback SET comments = ?, student_reply = ? WHERE id = ?", 
                           (new_comments, new_reply, row_id))
            migrated_count += 1
            
    conn.commit()
    conn.close()
    print(f"Migration completed successfully. Encrypted {migrated_count} records.")

if __name__ == "__main__":
    migrate()
