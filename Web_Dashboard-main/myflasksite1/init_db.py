# init_db.py
import sqlite3

DATABASE = 'users.db'

CREATE_TABLE_QUERY = '''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT DEFAULT 'user',
    profile_pic TEXT DEFAULT 'default_avatar.png',
    description TEXT,
    skills TEXT,
    github TEXT,
    linkedin TEXT,
    instagram TEXT,
    media_files TEXT
);
'''

def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute(CREATE_TABLE_QUERY)
    conn.commit()
    conn.close()
    print("✅ Database initialized successfully!")

if __name__ == "__main__":
    init_db()
