from flask import Flask, render_template, request, redirect, url_for, session, flash  # it create web application
import sqlite3  #connect's sql lite database
import os 
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'placementportal123'

DB = 'placement.db'  #DB file name

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
# USERS TABLE
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL,
        is_blacklisted INTEGER DEFAULT 0
    )''')

# COMPANIES TABLE
    c.execute('''CREATE TABLE IF NOT EXISTS companies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        company_name TEXT NOT NULL,
        hr_contact TEXT,
        website TEXT,
        approval_status TEXT DEFAULT 'Pending',
        FOREIGN KEY(user_id) REFERENCES users(id)
    )''')

#STUDENTS TABLE
    c.execute('''CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        full_name TEXT NOT NULL,
        email TEXT,
        phone TEXT,
        cgpa REAL,
        resume TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )''')

# PLACEMENT DRIVE TABLE
    c.execute('''CREATE TABLE IF NOT EXISTS drives (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company_id INTEGER NOT NULL,
        job_title TEXT NOT NULL,
        job_description TEXT,
        eligibility TEXT,
        deadline TEXT,
        status TEXT DEFAULT 'Pending',
        FOREIGN KEY(company_id) REFERENCES companies(id)
    )''')

# APPLICATION TABLE
    c.execute('''CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        drive_id INTEGER NOT NULL,
        apply_date TEXT,
        status TEXT DEFAULT 'Applied',
        FOREIGN KEY(student_id) REFERENCES students(id),
        FOREIGN KEY(drive_id) REFERENCES drives(id),
        UNIQUE(student_id, drive_id)
    )''')

    # create admin if not exists
    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        c.execute("INSERT INTO users (username, password, role) VALUES ('admin','admin123','admin')")

    conn.commit()
    conn.close()


#  AUTHENTICATION ROUTES ==>

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password)).fetchone()
        conn.close()
        if user:
            if user['is_blacklisted']:
                flash('Your account has been blacklisted.', 'danger')
                return redirect(url_for('login'))
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            elif user['role'] == 'company':
                return redirect(url_for('company_dashboard'))
            else:
                return redirect(url_for('student_dashboard'))
        else:
            flash('Wrong username or password', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/register/student', methods=['GET','POST'])
def register_student():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        full_name = request.form['full_name']
        email = request.form['email']
        phone = request.form['phone']
        cgpa = request.form['cgpa']
        conn = get_db()
        try:
            conn.execute("INSERT INTO users (username, password, role) VALUES (?,?,?)", (username, password, 'student'))
            conn.commit()
            user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            conn.execute("INSERT INTO students (user_id, full_name, email, phone, cgpa) VALUES (?,?,?,?,?)",
                         (user['id'], full_name, email, phone, cgpa))
            conn.commit()
            flash('Registered successfully! Please login.', 'success')
            return redirect(url_for('login'))
        except:
            flash('Username already taken.', 'danger')
        conn.close()
    return render_template('register_student.html')

@app.route('/register/company', methods=['GET','POST'])
def register_company():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        company_name = request.form['company_name']
        hr_contact = request.form['hr_contact']
        website = request.form['website']
        conn = get_db()
        try:
            conn.execute("INSERT INTO users (username, password, role) VALUES (?,?,?)", (username, password, 'company'))
            conn.commit()
            user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            conn.execute("INSERT INTO companies (user_id, company_name, hr_contact, website) VALUES (?,?,?,?)",
                         (user['id'], company_name, hr_contact, website))
            conn.commit()
            flash('Registered! Wait for admin approval before logging in.', 'success')
            return redirect(url_for('login'))
        except:
            flash('Username already taken.', 'danger')
        conn.close()
    return render_template('register_company.html')


# ADMIN ROUTES ==>

@app.route('/admin/dashboard')
def admin_dashboard():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    total_students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    total_companies = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    total_drives = conn.execute("SELECT COUNT(*) FROM drives").fetchone()[0]
    total_applications = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
    conn.close()
    return render_template('admin_dashboard.html',
        total_students=total_students,
        total_companies=total_companies,
        total_drives=total_drives,
        total_applications=total_applications)

@app.route('/admin/companies')
def admin_companies():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    search = request.args.get('search','')
    conn = get_db()
    if search:
        companies = conn.execute(
            "SELECT c.*, u.username, u.is_blacklisted FROM companies c JOIN users u ON c.user_id=u.id WHERE c.company_name LIKE ?",
            ('%'+search+'%',)).fetchall()
    else:
        companies = conn.execute(
            "SELECT c.*, u.username, u.is_blacklisted FROM companies c JOIN users u ON c.user_id=u.id").fetchall()
    conn.close()
    return render_template('admin_companies.html', companies=companies, search=search)

@app.route('/admin/company/approve/<int:cid>')
def approve_company(cid):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute("UPDATE companies SET approval_status='Approved' WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    flash('Company approved.', 'success')
    return redirect(url_for('admin_companies'))

@app.route('/admin/company/reject/<int:cid>')
def reject_company(cid):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute("UPDATE companies SET approval_status='Rejected' WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    flash('Company rejected.', 'info')
    return redirect(url_for('admin_companies'))

@app.route('/admin/company/blacklist/<int:uid>')
def blacklist_company(uid):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute("UPDATE users SET is_blacklisted=1 WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    flash('Company blacklisted.', 'warning')
    return redirect(url_for('admin_companies'))

@app.route('/admin/students')
def admin_students():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    search = request.args.get('search','')
    conn = get_db()
    if search:
        students = conn.execute(
            "SELECT s.*, u.username, u.is_blacklisted FROM students s JOIN users u ON s.user_id=u.id WHERE s.full_name LIKE ? OR CAST(s.id AS TEXT) LIKE ? OR s.email LIKE ?",
            ('%'+search+'%', '%'+search+'%', '%'+search+'%')).fetchall()
    else:
        students = conn.execute(
            "SELECT s.*, u.username, u.is_blacklisted FROM students s JOIN users u ON s.user_id=u.id").fetchall()
    conn.close()
    return render_template('admin_students.html', students=students, search=search)

@app.route('/admin/student/blacklist/<int:uid>')
def blacklist_student(uid):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute("UPDATE users SET is_blacklisted=1 WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    flash('Student blacklisted.', 'warning')
    return redirect(url_for('admin_students'))

@app.route('/admin/student/delete/<int:sid>')
def delete_student(sid):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    student = conn.execute("SELECT user_id FROM students WHERE id=?", (sid,)).fetchone()
    conn.execute("DELETE FROM applications WHERE student_id=?", (sid,))
    conn.execute("DELETE FROM students WHERE id=?", (sid,))
    conn.execute("DELETE FROM users WHERE id=?", (student['user_id'],))
    conn.commit()
    conn.close()
    flash('Student deleted.', 'info')
    return redirect(url_for('admin_students'))

@app.route('/admin/drives')
def admin_drives():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    drives = conn.execute(
        "SELECT d.*, c.company_name FROM drives d JOIN companies c ON d.company_id=c.id").fetchall()
    conn.close()
    return render_template('admin_drives.html', drives=drives)

@app.route('/admin/drive/approve/<int:did>')
def approve_drive(did):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute("UPDATE drives SET status='Approved' WHERE id=?", (did,))
    conn.commit()
    conn.close()
    flash('Drive approved.', 'success')
    return redirect(url_for('admin_drives'))

@app.route('/admin/drive/reject/<int:did>')
def reject_drive(did):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute("UPDATE drives SET status='Rejected' WHERE id=?", (did,))
    conn.commit()
    conn.close()
    flash('Drive rejected.', 'info')
    return redirect(url_for('admin_drives'))

@app.route('/admin/applications')
def admin_applications():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    apps = conn.execute(
        '''SELECT a.*, s.full_name, d.job_title, c.company_name
           FROM applications a
           JOIN students s ON a.student_id=s.id
           JOIN drives d ON a.drive_id=d.id
           JOIN companies c ON d.company_id=c.id''').fetchall()
    conn.close()
    return render_template('admin_applications.html', apps=apps)


# COMPANY ROUTES ==>

@app.route('/company/dashboard')
def company_dashboard():
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    conn = get_db()
    company = conn.execute("SELECT * FROM companies WHERE user_id=?", (session['user_id'],)).fetchone()
    if not company or company['approval_status'] != 'Approved':
        flash('Your company is not approved yet.', 'warning')
        conn.close()
        return render_template('pending.html')
    drives = conn.execute("SELECT * FROM drives WHERE company_id=?", (company['id'],)).fetchall()
    drive_data = []
    for d in drives:
        count = conn.execute("SELECT COUNT(*) FROM applications WHERE drive_id=?", (d['id'],)).fetchone()[0]
        drive_data.append({'drive': d, 'applicant_count': count})
    conn.close()
    return render_template('company_dashboard.html', company=company, drive_data=drive_data)

@app.route('/company/drive/create', methods=['GET','POST'])
def create_drive():
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    conn = get_db()
    company = conn.execute("SELECT * FROM companies WHERE user_id=?", (session['user_id'],)).fetchone()
    if not company or company['approval_status'] != 'Approved':
        flash('Not approved.', 'danger')
        conn.close()
        return redirect(url_for('company_dashboard'))
    if request.method == 'POST':
        job_title = request.form['job_title']
        job_desc = request.form['job_description']
        eligibility = request.form['eligibility']
        deadline = request.form['deadline']
        conn.execute("INSERT INTO drives (company_id, job_title, job_description, eligibility, deadline) VALUES (?,?,?,?,?)",
                     (company['id'], job_title, job_desc, eligibility, deadline))
        conn.commit()
        conn.close()
        flash('Drive created. Waiting for admin approval.', 'success')
        return redirect(url_for('company_dashboard'))
    conn.close()
    return render_template('create_drive.html')

@app.route('/company/drive/edit/<int:did>', methods=['GET','POST'])
def edit_drive(did):
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    conn = get_db()
    drive = conn.execute("SELECT * FROM drives WHERE id=?", (did,)).fetchone()
    if request.method == 'POST':
        job_title = request.form['job_title']
        job_desc = request.form['job_description']
        eligibility = request.form['eligibility']
        deadline = request.form['deadline']
        conn.execute("UPDATE drives SET job_title=?, job_description=?, eligibility=?, deadline=? WHERE id=?",
                     (job_title, job_desc, eligibility, deadline, did))
        conn.commit()
        conn.close()
        flash('Drive updated.', 'success')
        return redirect(url_for('company_dashboard'))
    conn.close()
    return render_template('edit_drive.html', drive=drive)

@app.route('/company/drive/delete/<int:did>')
def delete_drive(did):
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute("DELETE FROM applications WHERE drive_id=?", (did,))
    conn.execute("DELETE FROM drives WHERE id=?", (did,))
    conn.commit()
    conn.close()
    flash('Drive deleted.', 'info')
    return redirect(url_for('company_dashboard'))

@app.route('/company/drive/<int:did>/applicants')
def view_applicants(did):
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    conn = get_db()
    apps = conn.execute(
        '''SELECT a.*, s.full_name, s.email, s.phone, s.cgpa, s.resume
           FROM applications a JOIN students s ON a.student_id=s.id
           WHERE a.drive_id=?''', (did,)).fetchall()
    drive = conn.execute("SELECT * FROM drives WHERE id=?", (did,)).fetchone()
    conn.close()
    return render_template('view_applicants.html', apps=apps, drive=drive)

@app.route('/company/application/update/<int:app_id>/<status>')
def update_application(app_id, status):
    if session.get('role') != 'company':
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute("UPDATE applications SET status=? WHERE id=?", (status, app_id))
    conn.commit()
    app_row = conn.execute("SELECT drive_id FROM applications WHERE id=?", (app_id,)).fetchone()
    conn.close()
    flash(f'Status updated to {status}.', 'success')
    return redirect(url_for('view_applicants', did=app_row['drive_id']))


# STUDENT ROUTES ==>

@app.route('/student/dashboard')
def student_dashboard():
    if session.get('role') != 'student':
        return redirect(url_for('login'))
    conn = get_db()
    student = conn.execute("SELECT * FROM students WHERE user_id=?", (session['user_id'],)).fetchone()
    drives = conn.execute(
        "SELECT d.*, c.company_name FROM drives d JOIN companies c ON d.company_id=c.id WHERE d.status='Approved'").fetchall()
    applied_ids = [row['drive_id'] for row in conn.execute(
        "SELECT drive_id FROM applications WHERE student_id=?", (student['id'],)).fetchall()]
    my_apps = conn.execute(
        '''SELECT a.*, d.job_title, c.company_name
           FROM applications a JOIN drives d ON a.drive_id=d.id
           JOIN companies c ON d.company_id=c.id
           WHERE a.student_id=?''', (student['id'],)).fetchall()
    conn.close()
    return render_template('student_dashboard.html', student=student, drives=drives, applied_ids=applied_ids, my_apps=my_apps)

@app.route('/student/apply/<int:did>')
def apply_drive(did):
    if session.get('role') != 'student':
        return redirect(url_for('login'))
    conn = get_db()
    student = conn.execute("SELECT * FROM students WHERE user_id=?", (session['user_id'],)).fetchone()
    try:
        conn.execute("INSERT INTO applications (student_id, drive_id, apply_date) VALUES (?,?,?)",
                     (student['id'], did, datetime.now().strftime('%Y-%m-%d')))
        conn.commit()
        flash('Applied successfully!', 'success')
    except:
        flash('You have already applied for this drive.', 'warning')
    conn.close()
    return redirect(url_for('student_dashboard'))

@app.route('/student/profile', methods=['GET','POST'])
def student_profile():
    if session.get('role') != 'student':
        return redirect(url_for('login'))
    conn = get_db()
    student = conn.execute("SELECT * FROM students WHERE user_id=?", (session['user_id'],)).fetchone()
    if request.method == 'POST':
        full_name = request.form['full_name']
        email = request.form['email']
        phone = request.form['phone']
        cgpa = request.form['cgpa']
        resume = request.form['resume']
        conn.execute("UPDATE students SET full_name=?, email=?, phone=?, cgpa=?, resume=? WHERE user_id=?",
                     (full_name, email, phone, cgpa, resume, session['user_id']))
        conn.commit()
        flash('Profile updated.', 'success')
        return redirect(url_for('student_profile'))
    conn.close()
    return render_template('student_profile.html', student=student)


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
