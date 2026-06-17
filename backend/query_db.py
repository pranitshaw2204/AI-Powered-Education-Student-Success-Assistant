import sqlite3
conn = sqlite3.connect('feedback.db')
cursor = conn.cursor()
cursor.execute("SELECT * FROM users WHERE username IN ('admin', 'STU_POR_357')")
print(cursor.fetchall())
conn.close()
