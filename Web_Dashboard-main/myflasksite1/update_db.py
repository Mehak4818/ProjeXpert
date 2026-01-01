import sqlite3

conn = sqlite3.connect('users.db')
c = conn.cursor()

# --- Add new columns to users table if they don't exist ---
columns_to_add = [
    ("bio", "TEXT"),
    ("skills", "TEXT"),
    ("github", "TEXT"),
    ("linkedin", "TEXT"),
    ("department", "TEXT"),
    ("role", "TEXT DEFAULT 'student'"),
    ("instagram", "TEXT"),
    ("profile_pic", "TEXT DEFAULT 'default_avatar.png'")
]

# Get existing columns
c.execute("PRAGMA table_info(users);")
existing_cols = [col[1] for col in c.fetchall()]

for col_name, col_type in columns_to_add:
    if col_name not in existing_cols:
        try:
            c.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_type};")
            print(f"Added column: {col_name}")
        except Exception as e:
            print(f"Could not add column {col_name}: {e}")

# --- Create projects table if not exists ---
c.execute('''
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    title TEXT,
    description TEXT,
    media_path TEXT,
    FOREIGN KEY(user_id) REFERENCES users(id)
)
''')

# Show current columns in users table
c.execute("PRAGMA table_info(users);")
columns = c.fetchall()
print("Users table columns:")
for col in columns:
    print(col)

conn.commit()
conn.close()
print("✅ Database updated successfully.")
