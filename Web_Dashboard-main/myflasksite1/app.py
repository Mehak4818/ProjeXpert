# app.py
import os
import sqlite3
import requests
from flask import Flask, render_template, request, redirect, url_for, session, g, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps

# ---------- Configuration ----------
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET") or "dev-secret-change-me"
DATABASE = 'users.db'

# Uploads
UPLOAD_FOLDER = os.path.join('static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_IMAGE_EXT = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
ALLOWED_MEDIA_EXT = ALLOWED_IMAGE_EXT.union({'mp4', 'mov', 'avi', 'mkv'})

# reCAPTCHA secret (set as environment variable)
RECAPTCHA_SECRET = os.environ.get('RECAPTCHA_SECRET')  # <- set this before running

# ---------- DB helpers ----------
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

def query_db(query, args=(), one=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

def execute_db(query, args=()):
    db = get_db()
    cur = db.execute(query, args)
    db.commit()
    return cur.lastrowid

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

# Ensure DB exists and table present
def init_db():
    with app.app_context():
        get_db().execute('''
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
        )
        ''')
        get_db().commit()

init_db()

# ---------- Auth helpers ----------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in to access that page.")
            return redirect(url_for('login', next=request.path))
        return f(*args, **kwargs)
    return decorated_function

def get_current_user():
    if 'user_id' in session:
        user = query_db('SELECT id, name, email, role, profile_pic, department, skills, github, linkedin, instagram, media_files FROM users WHERE id = ?', (session['user_id'],), one=True)
        return user
    return None

# ---------- Utility ----------
def allowed_file(filename, allowed_set):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_set

# ---------- Routes ----------
@app.route('/')
def index():
    prof_count_row = query_db("SELECT COUNT(*) as cnt FROM users WHERE role = 'prof'", one=True)
    prof_count = prof_count_row['cnt'] if prof_count_row else 0
    return render_template('index.html', prof_count=prof_count)

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        # Demo: do nothing heavy; in production you'd send email or store message.
        return redirect(url_for('thanks_for_contacting'))
    return render_template('contact.html')

@app.route('/thanks_for_contacting')
def thanks_for_contacting():
    return render_template('thanks_for_contacting.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('home'))

    error = None
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        # server-side checkbox captcha (optional fallback)
        '''robot_check = request.form.get('not_robot')
        if not robot_check and (not request.form.get('g-recaptcha-response')):
            error = "Please confirm you're not a robot."
            return render_template('login.html', error=error)'''

        user = query_db('SELECT * FROM users WHERE email = ?', (email,), one=True)
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            flash("Logged in successfully.")
            next_page = request.args.get('next')
            return redirect(next_page or url_for('home'))
        else:
            error = "Invalid credentials."
    return render_template('login.html', error=error, site_key=os.environ.get('RECAPTCHA_SITE_KEY'))
# ...existing code...

# ...existing code...py

@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out.")
    return redirect(url_for('index'))

@app.route('/home')
@login_required
def home():
    user = get_current_user()
    projects = query_db('''
        SELECT p.*, u.name, u.email FROM projects p
        JOIN users u ON p.user_id = u.id
        ORDER BY p.id DESC
    ''')
    profs = query_db("SELECT * FROM users WHERE role = 'prof'")
    students = query_db("SELECT * FROM users WHERE role = 'student'")
    return render_template('home.html', user=user, projects=projects, profs=profs, students=students)
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if 'user_id' in session:
        return redirect(url_for('home'))

    error = None
    if request.method == 'POST':
        # 1. Collect fields
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        department = request.form.get('department', '')
        skills = request.form.get('skills', '')  # comma-separated
        github = request.form.get('github', '')
        linkedin = request.form.get('linkedin', '')
        instagram = request.form.get('instagram', '')
        role = request.form.get('role', 'student')  # 'prof' or 'student'

        # 2. Validate form basics
        if not name or not email or not password or not role:
            return render_template('signup.html', error="Please fill all required fields.")

        # 3. Password strength check (8+, upper, lower, digit, symbol)
        import re
        pattern = r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&\-\_])[A-Za-z\d@$!%*?&\-\_]{8,}$'
        if not re.match(pattern, password):
            return render_template('signup.html', error="Password must be 8+ chars and include uppercase, lowercase, number and special char.")

        # 4. Check existing user
        existing = query_db('SELECT id FROM users WHERE email = ?', (email,), one=True)
        if existing:
            return render_template('signup.html', error="Email already registered. Please login.")

        # 5. Handle profile picture
        profile_pic = request.files.get('profile_pic')
        profile_filename = "default_avatar.png"
        if profile_pic and profile_pic.filename:
            if allowed_file(profile_pic.filename, ALLOWED_IMAGE_EXT):
                fname = secure_filename(profile_pic.filename)
                save_path = os.path.join(app.config['UPLOAD_FOLDER'], fname)
                profile_pic.save(save_path)
                profile_filename = fname
            else:
                return render_template('signup.html', error="Profile picture file type not allowed.")

        # 6. Handle media files (optional multiple)
        media_files = request.files.getlist('media_files')
        media_filenames = []
        for f in media_files:
            if f and f.filename:
                if allowed_file(f.filename, ALLOWED_MEDIA_EXT):
                    fname = secure_filename(f.filename)
                    save_path = os.path.join(app.config['UPLOAD_FOLDER'], fname)
                    f.save(save_path)
                    media_filenames.append(fname)
                else:
                    return render_template('signup.html', error="One of the media files has an unsupported type.")

        # 7. Hash password and insert to DB
        pw_hash = generate_password_hash(password)
        execute_db('''
            INSERT INTO users (name, email, password_hash, role, profile_pic, department, skills, github, linkedin, instagram, media_files)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (name, email, pw_hash, role, profile_filename, department, skills, github, linkedin, instagram, ','.join(media_filenames)))

        flash("Account created successfully! Please log in.")
        return redirect(url_for('login'))

    return render_template('signup.html', error=error)

@app.route('/upload_project', methods=['GET', 'POST'])
@login_required
def upload_project():
    user = get_current_user()
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        file = request.files['media']

        if file:
            filename = file.filename
            path = os.path.join('static/uploads/projects', filename)
            file.save(path)
        else:
            filename = ''

        execute_db('INSERT INTO projects (user_id, title, description, media_path) VALUES (?, ?, ?, ?)',
                   (user['id'], title, description, filename))
        flash("Project uploaded successfully!")
        return redirect(url_for('home'))

    return render_template('upload_project.html', user=user)


@app.route('/search')
@login_required
def search_page():
    return render_template('search.html')

@app.route('/profs')
@login_required
def profs():
    prof_list = query_db("SELECT * FROM users WHERE role = 'prof'")
    return render_template('profs.html', profs=prof_list)

# ...existing code...
@app.route('/profile/<int:user_id>')
@login_required
def profile(user_id):
    user = query_db('SELECT * FROM users WHERE id = ?', (user_id,), one=True)
    if not user:
        flash("User not found.")
        return redirect(url_for('home'))
    return render_template('profile.html', user=user)
# ...existing code...

# API endpoints
@app.route('/api/search_users', methods=['GET'])
@login_required
def api_search_users():
    name = request.args.get('name', '').strip()
    role = request.args.get('role', '').strip()
    skills = request.args.get('skills', '').strip()

    query = "SELECT id, name, email, role, skills FROM users WHERE 1=1"
    params = []
    if name:
        query += " AND name LIKE ?"
        params.append(f"%{name}%")
    if role:
        query += " AND role = ?"
        params.append(role)
    if skills:
        skill_list = [s.strip().lower() for s in skills.split(',') if s.strip()]
        for skill in skill_list:
            query += " AND LOWER(skills) LIKE ?"
            params.append(f"%{skill}%")

    rows = query_db(query, params)
    users = [dict(r) for r in rows]
    return jsonify({'results': users})

@app.route('/api/prof_count')
def api_prof_count():
    row = query_db("SELECT COUNT(*) as cnt FROM users WHERE role = 'prof'", one=True)
    cnt = row['cnt'] if row else 0
    return jsonify({'professor_count': cnt})
# ...existing code...
# ...existing code...
@app.route('/update_profile', methods=['GET', 'POST'])
@login_required
def update_profile():
    user = get_current_user()
    if request.method == 'POST':
        name = request.form.get('name')
        department = request.form.get('department')
        skills = request.form.get('skills')
        github = request.form.get('github')
        linkedin = request.form.get('linkedin')
        instagram = request.form.get('instagram')

        # Handle file upload
        file = request.files.get('profile_pic')
        filename = user['profile_pic']  # Keep old one if not replaced
        if file and file.filename:
            filename = secure_filename(file.filename)
            upload_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(upload_path)

        execute_db('''
            UPDATE users
            SET name=?, department=?, skills=?, github=?, linkedin=?, instagram=?, profile_pic=?
            WHERE id=?
        ''', (name, department, skills, github, linkedin, instagram, filename, user['id']))

        flash("Profile updated successfully.")
        return redirect(url_for('profile_updated'))

    return render_template('update_profile.html', user=user)
# ...existing code...
# ...existing code...



@app.route('/thanks_for_applying')
@login_required
def thanks_for_applying():
    return render_template('thanks_for_applying.html')

@app.route('/apply/<int:project_id>', methods=['GET', 'POST'])
@login_required
def apply(project_id):
    project = query_db('SELECT * FROM projects WHERE id = ?', (project_id,), one=True)
    if not project:
        flash("Project not found.")
        return redirect(url_for('home'))
    if request.method == 'POST':
        user = get_current_user()
        name = user['name']
        email = user['email']
        skills = request.form['skills']
        about = request.form['about']
        execute_db(
            'INSERT INTO applications (project_id, name, email, skills, about) VALUES (?, ?, ?, ?, ?)',
            (project_id, name, email, skills, about)
        )
        return redirect(url_for('thanks_for_applying'))
    return render_template('apply.html', project=project)


# ...existing code...
@app.route('/project/<int:project_id>/applicants', methods=['GET', 'POST'])
@login_required
def project_applicants(project_id):
    project = query_db('SELECT * FROM projects WHERE id = ?', (project_id,), one=True)
    applicants = query_db('SELECT * FROM applications WHERE project_id = ?', (project_id,))
    applicant_profiles = []
    for app in applicants:
        user = query_db('SELECT * FROM users WHERE email = ?', (app['email'],), one=True)
        applicant_profiles.append({'application': app, 'user': user})
    return render_template('project_applicants.html', project=project, applicant_profiles=applicant_profiles)
# ...existing code...

# ...existing code...
@app.route('/accept_applicant/<int:application_id>', methods=['POST'])
@login_required
def accept_applicant(application_id):
    flash("Request Accepted")
    return redirect(request.referrer or url_for('home'))



# ...existing code...


@app.route('/profile_updated')
@login_required
def profile_updated():
    return render_template('profile_updated.html')




@app.route('/myprojects')
@login_required
def my_projects():
    user = get_current_user()
    user_projects = query_db('SELECT * FROM projects WHERE user_id = ?', (user['id'],))
    participating_projects = []  # Add logic if you track participation
    return render_template('myprojects.html', user=user, user_projects=user_projects, participating_projects=participating_projects)


if __name__ == '__main__':
    # Helpful: show helpful error if recaptcha not set in dev
    if not RECAPTCHA_SECRET:
        print("WARNING: RECAPTCHA_SECRET env var not set. Signup will fail reCAPTCHA.")
    app.run()




