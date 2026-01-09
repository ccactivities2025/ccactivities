import os
import base64
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from functools import wraps
from datetime import datetime, timedelta
from dotenv import load_dotenv
from supabase import create_client, Client
import json
from werkzeug.utils import secure_filename

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'your-secret-key-here-change-in-production')
app.permanent_session_lifetime = timedelta(days=7)

# Configure upload folder
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads', 'profiles')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Ensure upload folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Initialize Supabase client
supabase_url = os.getenv('SUPABASE_URL')
supabase_key = os.getenv('SUPABASE_KEY')
supabase: Client = create_client(supabase_url, supabase_key)

# ========================
# BEFORE REQUEST - Load profile picture for students
# ========================

@app.before_request
def load_student_profile_picture():
    """Load profile picture into session for students if not already present"""
    if session.get('role') == 'student' and session.get('student_id'):
        if 'profile_picture' not in session or session.get('profile_picture') is None:
            try:
                student_result = supabase.table('students').select('profile_picture').eq('student_id', session.get('student_id')).execute()
                if student_result.data and student_result.data[0].get('profile_picture'):
                    session['profile_picture'] = student_result.data[0]['profile_picture']
            except:
                pass

# ========================
# DECORATORS
# ========================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def admin_or_coordinator_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        if session.get('role') not in ['admin', 'coordinator']:
            flash('Access denied.', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# ========================
# HELPER FUNCTIONS
# ========================

def get_current_academic_year():
    today = datetime.now()
    if today.month >= 6:  # June onwards is new academic year
        return f"{today.year}-{str(today.year + 1)[2:]}"
    else:
        return f"{today.year - 1}-{str(today.year)[2:]}"

def get_dashboard_stats():
    """Get statistics for dashboard"""
    try:
        # Total students
        students = supabase.table('students').select('id', count='exact').execute()
        total_students = students.count if students.count else 0
        
        # Activities verified
        verified = supabase.table('activities').select('id', count='exact').eq('status', 'verified').execute()
        activities_verified = verified.count if verified.count else 0
        
        # Total activities
        total_activities = supabase.table('activities').select('id', count='exact').execute()
        total_count = total_activities.count if total_activities.count else 0
        
        # Completion rate
        completion_rate = round((activities_verified / total_count * 100) if total_count > 0 else 0, 1)
        
        # Pending actions
        pending = supabase.table('activities').select('id', count='exact').eq('status', 'pending').execute()
        pending_action = pending.count if pending.count else 0
        
        # Rejected count
        rejected = supabase.table('activities').select('id', count='exact').eq('status', 'rejected').execute()
        rejected_count = rejected.count if rejected.count else 0
        
        # Total departments
        departments = supabase.table('departments').select('id', count='exact').execute()
        total_departments = departments.count if departments.count else 0
        
        return {
            'total_students': total_students,
            'activities_verified': activities_verified,
            'completion_rate': completion_rate,
            'pending_action': pending_action,
            'rejected_count': rejected_count,
            'total_departments': total_departments
        }
    except Exception as e:
        print(f"Error getting stats: {e}")
        return {
            'total_students': 0,
            'activities_verified': 0,
            'completion_rate': 0,
            'pending_action': 0,
            'rejected_count': 0,
            'total_departments': 0
        }

def get_dashboard_stats_for_department(department):
    """Get statistics for dashboard filtered by department"""
    try:
        # Get students in this department
        students_result = supabase.table('students').select('id').eq('department', department).execute()
        student_ids = [s['id'] for s in students_result.data] if students_result.data else []
        total_students = len(student_ids)
        
        if not student_ids:
            return {
                'total_students': 0,
                'activities_verified': 0,
                'completion_rate': 0,
                'pending_action': 0,
                'rejected_count': 0
            }
        
        # Get activities for these students
        activities = supabase.table('activities').select('id, status').in_('student_id', student_ids).execute()
        activities_data = activities.data if activities.data else []
        
        # Count by status
        activities_verified = len([a for a in activities_data if a.get('status') == 'verified'])
        pending_action = len([a for a in activities_data if a.get('status') == 'pending'])
        rejected_count = len([a for a in activities_data if a.get('status') == 'rejected'])
        total_count = len(activities_data)
        
        # Completion rate
        completion_rate = round((activities_verified / total_count * 100) if total_count > 0 else 0, 1)
        
        return {
            'total_students': total_students,
            'activities_verified': activities_verified,
            'completion_rate': completion_rate,
            'pending_action': pending_action,
            'rejected_count': rejected_count
        }
    except Exception as e:
        print(f"Error getting department stats: {e}")
        return {
            'total_students': 0,
            'activities_verified': 0,
            'completion_rate': 0,
            'pending_action': 0,
            'rejected_count': 0
        }

def get_department_stats():
    """Get completion rates per department from database using short codes"""
    stats = {}
    
    try:
        # Get all departments from database with code (short form)
        dept_result = supabase.table('departments').select('code').order('code').execute()
        departments = [d['code'] for d in dept_result.data] if dept_result.data else []
        
        if not departments:
            # Fallback to departments from students table if departments table is empty
            students_result = supabase.table('students').select('department').execute()
            if students_result.data:
                departments = list(set([s['department'] for s in students_result.data if s.get('department')]))
        
        # Get total criteria count once
        criteria_result = supabase.table('criteria').select('id').execute()
        criteria_count = len(criteria_result.data) if criteria_result.data else 5
        
        for dept in departments:
            # Get students in department (match by code)
            dept_students = supabase.table('students').select('id').eq('department', dept).execute()
            student_count = len(dept_students.data) if dept_students.data else 0
            
            if student_count > 0:
                # Get verified activities for these students
                student_ids = [s['id'] for s in dept_students.data]
                verified = supabase.table('activities').select('id').in_('student_id', student_ids).eq('status', 'verified').execute()
                verified_count = len(verified.data) if verified.data else 0
                
                # Calculate completion rate based on actual criteria count
                expected = student_count * criteria_count
                stats[dept] = round((verified_count / expected * 100) if expected > 0 else 0, 1)
            else:
                stats[dept] = 0
                
    except Exception as e:
        print(f"Error getting department stats: {e}")
    
    # Return empty dict if no stats - chart will handle gracefully
    return stats

def get_recent_activities(limit=10):
    """Get recent activity submissions"""
    try:
        result = supabase.table('activities').select(
            '*, students(name, student_id, department)'
        ).order('created_at', desc=True).limit(limit).execute()
        return result.data if result.data else []
    except Exception as e:
        print(f"Error getting recent activities: {e}")
        return []

def get_recent_activities_for_department(department, limit=10):
    """Get recent activity submissions for a specific department"""
    try:
        result = supabase.table('activities').select(
            '*, students(name, student_id, department)'
        ).order('created_at', desc=True).limit(50).execute()
        
        # Filter by department
        activities = result.data if result.data else []
        dept_activities = [
            a for a in activities 
            if a.get('students') and a['students'].get('department') == department
        ][:limit]
        
        return dept_activities
    except Exception as e:
        print(f"Error getting recent activities: {e}")
        return []

# ========================
# ROUTES - AUTH
# ========================

@app.route('/favicon.ico')
def favicon():
    return '', 204  # Return empty response with no content

@app.route('/')
def index():
    if 'user_id' in session:
        if session.get('role') == 'student':
            return redirect(url_for('data_entry'))
        return redirect(url_for('dashboard'))
    # Redirect directly to student login page instead of admin login
    return redirect(url_for('student_login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        
        if not email or not password:
            flash('Please enter both email and password.', 'danger')
            return render_template('login.html')
        
        try:
            # Check user in database
            result = supabase.table('users').select('*').eq('email', email).execute()
            
            if result.data and len(result.data) > 0:
                user = result.data[0]
                # Simple password check (in production, use proper hashing)
                if user['password'] == password:
                    session.permanent = True
                    session['user_id'] = user['id']
                    session['email'] = user['email']
                    session['name'] = user['name']
                    session['role'] = user['role']
                    session['department'] = user.get('department', '')
                    
                    flash(f'Welcome back, {user["name"]}!', 'success')
                    
                    # Redirect based on role
                    if user['role'] == 'student':
                        return redirect(url_for('data_entry'))
                    else:
                        # Both admin and coordinator go to dashboard
                        return redirect(url_for('dashboard'))
                else:
                    flash('Invalid password.', 'danger')
            else:
                flash('User not found.', 'danger')
                
        except Exception as e:
            flash(f'Login error: {str(e)}', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# ========================
# ROUTES - STUDENT LOGIN (Separate)
# ========================

@app.route('/student-login', methods=['GET', 'POST'])
def student_login():
    if request.method == 'POST':
        student_id = request.form.get('student_id', '').strip()
        password = request.form.get('password', '').strip()
        
        if not student_id or not password:
            flash('Please enter both Student ID and password.', 'danger')
            return render_template('student_login.html')
        
        try:
            # Check if student exists in students table
            student = supabase.table('students').select('*').eq('student_id', student_id).execute()
            
            if student.data and len(student.data) > 0:
                student_data = student.data[0]
                
                # Check user credentials (student_id as username)
                user = supabase.table('users').select('*').eq('email', student_id).execute()
                
                if user.data and len(user.data) > 0:
                    user_data = user.data[0]
                    if user_data['password'] == password:
                        session.permanent = True
                        session['user_id'] = user_data['id']
                        session['student_db_id'] = student_data['id']
                        session['student_id'] = student_id
                        session['email'] = student_id
                        session['name'] = student_data['name']
                        session['role'] = 'student'
                        session['department'] = student_data.get('department', '')
                        session['profile_picture'] = student_data.get('profile_picture', '')
                        
                        flash(f'Welcome, {student_data["name"]}!', 'success')
                        return redirect(url_for('student_profile'))
                    else:
                        flash('Invalid password.', 'danger')
                else:
                    # Auto-create user account for student if not exists
                    # Default password is student_id (they should change it)
                    if password == student_id:  # First time login with student_id as password
                        new_user = {
                            'name': student_data['name'],
                            'email': student_id,
                            'password': student_id,
                            'role': 'student',
                            'department': student_data.get('department', ''),
                            'created_at': datetime.now().isoformat()
                        }
                        result = supabase.table('users').insert(new_user).execute()
                        
                        if result.data:
                            session.permanent = True
                            session['user_id'] = result.data[0]['id']
                            session['student_db_id'] = student_data['id']
                            session['student_id'] = student_id
                            session['email'] = student_id
                            session['name'] = student_data['name']
                            session['role'] = 'student'
                            session['department'] = student_data.get('department', '')
                            session['profile_picture'] = student_data.get('profile_picture', '')
                            
                            flash(f'Welcome, {student_data["name"]}! Your account has been created.', 'success')
                            return redirect(url_for('student_profile'))
                    else:
                        flash('Invalid password. First time? Use your Student ID as password.', 'danger')
            else:
                flash('Student ID not found. Contact admin to register.', 'danger')
                
        except Exception as e:
            flash(f'Login error: {str(e)}', 'danger')
            
    return render_template('student_login.html')

# ========================
# ROUTES - DASHBOARD
# ========================

@app.route('/dashboard')
@admin_or_coordinator_required
def dashboard():
    user_role = session.get('role')
    user_department = session.get('department', '')
    
    if user_role == 'coordinator' and user_department:
        # Coordinator sees only their department data
        stats = get_dashboard_stats_for_department(user_department)
        dept_stats = {user_department: stats['completion_rate']}  # Only their department
        recent = get_recent_activities_for_department(user_department)
    else:
        # Admin sees all data
        stats = get_dashboard_stats()
        dept_stats = get_department_stats()
        recent = get_recent_activities()
    
    return render_template('dashboard.html', 
                         stats=stats, 
                         dept_stats=dept_stats,
                         recent_activities=recent,
                         academic_year=get_current_academic_year(),
                         is_coordinator=(user_role == 'coordinator'),
                         user_department=user_department)

# ========================
# ROUTES - DATA ENTRY (Redirects to appropriate portal)
# ========================

@app.route('/entry', methods=['GET', 'POST'])
@login_required
def data_entry():
    # Only students can submit activities - redirect all to student portal
    if session.get('role') == 'student':
        return redirect(url_for('student_profile'))
    else:
        # Admins/coordinators don't have data entry - redirect to dashboard
        flash('Data entry is only available for students.', 'info')
        return redirect(url_for('dashboard'))

@app.route('/api/student/<student_id>')
@login_required
def get_student_info(student_id):
    """API to get student details by student_id"""
    try:
        result = supabase.table('students').select('*').eq('student_id', student_id).execute()
        if result.data:
            return jsonify(result.data[0])
        return jsonify({'error': 'Student not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ========================
# ROUTES - STUDENT DATA ENTRY (Student Portal)
# ========================

@app.route('/student/submit', methods=['GET', 'POST'])
@login_required
def student_data_entry():
    """Student-specific data entry - uses student_base.html template"""
    # Ensure only students can access this
    if session.get('role') != 'student':
        flash('This page is for students only.', 'warning')
        return redirect(url_for('data_entry'))
    
    student_db_id = session.get('student_db_id')
    
    if request.method == 'POST':
        try:
            criterion = request.form.get('criterion')
            activity_date = request.form.get('activity_date')
            activity_name = request.form.get('activity_name')
            evidence_type = request.form.get('evidence_type')
            evidence_link = request.form.get('evidence_link', '')
            description = request.form.get('description', '')
            academic_year = request.form.get('academic_year', get_current_academic_year())
            
            # Handle file upload to Supabase Storage
            evidence_file = None
            if 'evidence_file' in request.files:
                file = request.files['evidence_file']
                if file and file.filename:
                    # Create unique filename
                    filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{session.get('student_id', 'unknown')}_{file.filename}"
                    
                    try:
                        # Read file content
                        file_content = file.read()
                        
                        # Upload to Supabase Storage bucket "Evedence_files"
                        storage_response = supabase.storage.from_('Evedence_files').upload(
                            filename,
                            file_content,
                            {"content-type": file.content_type}
                        )
                        
                        # Get public URL
                        evidence_file = supabase.storage.from_('Evedence_files').get_public_url(filename)
                        
                    except Exception as upload_error:
                        print(f"File upload error: {upload_error}")
                        flash(f'File upload failed: {str(upload_error)}', 'warning')
            
            # Get mentor name
            mentor_name = request.form.get('mentor_name', '')
            
            # Insert activity
            activity_data = {
                'student_id': student_db_id,
                'criterion': criterion,
                'activity_date': activity_date,
                'activity_name': activity_name,
                'description': description,
                'mentor_name': mentor_name,
                'evidence_type': evidence_type,
                'evidence_link': evidence_link,
                'evidence_file': evidence_file,
                'academic_year': academic_year,
                'status': 'pending',
                'submitted_by': session.get('user_id'),
                'created_at': datetime.now().isoformat()
            }
            
            result = supabase.table('activities').insert(activity_data).execute()
            
            if result.data:
                flash('Activity submitted successfully! It will be reviewed by admin.', 'success')
            else:
                flash('Error submitting activity.', 'danger')
                
        except Exception as e:
            flash(f'Error: {str(e)}', 'danger')
        
        return redirect(url_for('student_data_entry'))
    
    # GET request
    try:
        criteria = supabase.table('criteria').select('*').order('id').execute()
        # Get student's recent activities
        recent_activities = supabase.table('activities').select('*').eq('student_id', student_db_id).order('created_at', desc=True).limit(5).execute()
    except:
        criteria = {'data': []}
        recent_activities = {'data': []}
    
    return render_template('student_data_entry.html',
                         criteria=criteria.data if criteria.data else [],
                         recent_activities=recent_activities.data if recent_activities.data else [],
                         academic_year=get_current_academic_year(),
                         student_db_id=student_db_id,
                         active_page='data_entry')

# ========================
# ROUTES - STUDENT PROFILE
# ========================

@app.route('/student/profile', methods=['GET', 'POST'])
@login_required
def student_profile():
    """Student profile page"""
    if session.get('role') != 'student':
        flash('This page is only for students.', 'warning')
        return redirect(url_for('dashboard'))
    
    user_id = session.get('user_id')
    student_id = session.get('student_id')
    user = None
    student = None
    
    try:
        result = supabase.table('users').select('*').eq('id', user_id).execute()
        if result.data:
            user = result.data[0]
        
        # Fetch student record for profile picture
        if student_id:
            student_result = supabase.table('students').select('*').eq('student_id', student_id).execute()
            if student_result.data:
                student = student_result.data[0]
    except:
        pass
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        try:
            update_data = {}
            
            if name:
                update_data['name'] = name
                session['name'] = name
            
            if new_password:
                if new_password != confirm_password:
                    flash('Passwords do not match.', 'danger')
                    return redirect(url_for('student_profile'))
                if len(new_password) < 4:
                    flash('Password must be at least 4 characters.', 'danger')
                    return redirect(url_for('student_profile'))
                update_data['password'] = new_password
            
            if update_data:
                supabase.table('users').update(update_data).eq('id', user_id).execute()
                flash('Profile updated successfully!', 'success')
            else:
                flash('No changes to save.', 'info')
                
        except Exception as e:
            flash(f'Error updating profile: {str(e)}', 'danger')
        
        return redirect(url_for('student_profile'))
    
    return render_template('student_profile.html', user=user, student=student, active_page='profile')


@app.route('/student/profile/picture', methods=['POST'])
@login_required
def update_student_profile_picture():
    """Update student profile picture"""
    if session.get('role') != 'student':
        flash('This feature is only for students.', 'warning')
        return redirect(url_for('dashboard'))
    
    student_id = session.get('student_id')
    if not student_id:
        flash('Student ID not found.', 'danger')
        return redirect(url_for('student_profile'))
    
    cropped_image = request.form.get('cropped_image', '')
    
    if cropped_image and cropped_image.startswith('data:image'):
        try:
            # Fetch student record
            student_result = supabase.table('students').select('id, profile_picture').eq('student_id', student_id).execute()
            if not student_result.data:
                flash('Student record not found.', 'danger')
                return redirect(url_for('student_profile'))
            
            student = student_result.data[0]
            old_picture = student.get('profile_picture')
            
            # Decode base64 image
            header, encoded = cropped_image.split(',', 1)
            image_data = base64.b64decode(encoded)
            
            # Generate unique filename
            ext = 'jpg'
            if 'png' in header:
                ext = 'png'
            elif 'gif' in header:
                ext = 'gif'
            elif 'webp' in header:
                ext = 'webp'
            
            filename = f"profile_{student_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.{ext}"
            # UPLOAD_FOLDER already points to .../static/uploads/profiles
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            
            # Save image
            with open(filepath, 'wb') as f:
                f.write(image_data)
            
            # Update database
            profile_picture_url = f"/static/uploads/profiles/{filename}"
            supabase.table('students').update({'profile_picture': profile_picture_url}).eq('student_id', student_id).execute()
            
            # Update session with new profile picture
            session['profile_picture'] = profile_picture_url
            
            # Delete old picture if exists (use absolute path)
            if old_picture and old_picture.startswith('/static/uploads/'):
                old_path = old_picture.lstrip('/')
                abs_old_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), old_path)
                if os.path.exists(abs_old_path):
                    os.remove(abs_old_path)
            
            flash('Profile picture updated successfully!', 'success')
        except Exception as e:
            flash(f'Error uploading picture: {str(e)}', 'danger')
    else:
        flash('No image provided.', 'warning')
    
    return redirect(url_for('student_profile'))

# ========================
# ROUTES - STUDENTS
# ========================

@app.route('/students')
@admin_or_coordinator_required
def students_list():
    # Check if user is a coordinator - filter by their department
    user_role = session.get('role')
    user_department = session.get('department', '')
    students_data = []
    departments = []
    department = ''
    search = ''
    
    try:
        # Get query parameters for filtering
        department = request.args.get('department', '')
        search = request.args.get('search', '').strip().lower()
        
        query = supabase.table('students').select('*')
        
        # If coordinator, force filter to their department only
        if user_role == 'coordinator' and user_department:
            query = query.eq('department', user_department)
            department = user_department  # Lock the filter
        elif department:
            query = query.eq('department', department)
        
        result = query.order('student_id').execute()
        students_data = result.data if result.data else []
        
        # Filter by search in Python (more reliable than Supabase or_)
        if search:
            students_data = [
                s for s in students_data 
                if search in s.get('name', '').lower() or search in s.get('student_id', '').lower()
            ]
        
        # Get departments for filter dropdown
        if user_role == 'coordinator' and user_department:
            # Coordinator only sees their department
            departments = [user_department]
        else:
            # Admin sees all departments
            depts = supabase.table('students').select('department').execute()
            departments = list(set([d['department'] for d in depts.data if d.get('department')])) if depts.data else []
        
    except Exception as e:
        print(f"Error in students_list: {e}")
    
    return render_template('students.html',
                         students=students_data,
                         departments=sorted(departments) if departments else [],
                         current_department=department,
                         search_query=request.args.get('search', ''),
                         is_coordinator=(user_role == 'coordinator'))

@app.route('/students/add', methods=['GET', 'POST'])
@admin_or_coordinator_required
def add_student():
    user_role = session.get('role')
    user_department = session.get('department', '')
    
    if request.method == 'POST':
        try:
            student_id = request.form.get('student_id', '').strip()
            
            # Check if student_id already exists
            existing = supabase.table('students').select('id').eq('student_id', student_id).execute()
            if existing.data:
                flash(f'Student ID "{student_id}" already exists. Please use a different ID.', 'danger')
                # Fetch departments for dropdown
                departments = get_departments()
                return render_template('add_student.html', 
                                      departments=departments,
                                      is_coordinator=(user_role == 'coordinator'),
                                      user_department=user_department)
            
            # For coordinators, force their department
            department = request.form.get('department')
            if user_role == 'coordinator' and user_department:
                department = user_department
            
            student_data = {
                'student_id': student_id,
                'name': request.form.get('name'),
                'email': request.form.get('email', ''),
                'phone': request.form.get('phone', ''),
                'department': department,
                'batch': request.form.get('batch'),
                'section': request.form.get('section', ''),
                'created_at': datetime.now().isoformat()
            }
            
            result = supabase.table('students').insert(student_data).execute()
            
            if result.data:
                flash('Student added successfully!', 'success')
                return redirect(url_for('students_list'))
            else:
                flash('Error adding student.', 'danger')
                
        except Exception as e:
            error_msg = str(e)
            if '23505' in error_msg or 'duplicate' in error_msg.lower():
                flash(f'Student ID already exists. Please use a different ID.', 'danger')
            else:
                flash(f'Error: {error_msg}', 'danger')
    
    # Fetch departments for dropdown
    departments = get_departments()
    return render_template('add_student.html', 
                          departments=departments,
                          is_coordinator=(user_role == 'coordinator'),
                          user_department=user_department)

@app.route('/students/<int:id>')
@login_required
def student_detail(id):
    try:
        student = supabase.table('students').select('*').eq('id', id).execute()
        activities = supabase.table('activities').select('*').eq('student_id', id).order('activity_date', desc=True).execute()
        
        if not student.data:
            flash('Student not found.', 'danger')
            return redirect(url_for('students_list'))
        
        return render_template('student_detail.html',
                             student=student.data[0],
                             activities=activities.data if activities.data else [])
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('students_list'))

@app.route('/students/edit/<int:id>', methods=['GET', 'POST'])
@admin_or_coordinator_required
def edit_student(id):
    """Edit student profile - accessible by admin and coordinator"""
    user_role = session.get('role')
    user_department = session.get('department', '')
    
    try:
        # Fetch student
        student = supabase.table('students').select('*').eq('id', id).execute()
        
        if not student.data:
            flash('Student not found.', 'danger')
            return redirect(url_for('students_list'))
        
        student_data = student.data[0]
        
        # Coordinators can only edit students in their department
        if user_role == 'coordinator' and user_department:
            if student_data.get('department') != user_department:
                flash('You can only edit students in your department.', 'danger')
                return redirect(url_for('students_list'))
        
        if request.method == 'POST':
            # For coordinators, force their department
            department = request.form.get('department')
            if user_role == 'coordinator' and user_department:
                department = user_department
            
            update_data = {
                'student_id': request.form.get('student_id'),
                'name': request.form.get('name'),
                'email': request.form.get('email', ''),
                'phone': request.form.get('phone', ''),
                'department': department,
                'batch': request.form.get('batch'),
                'section': request.form.get('section', ''),
            }
            
            result = supabase.table('students').update(update_data).eq('id', id).execute()
            
            if result.data:
                flash('Student updated successfully!', 'success')
                return redirect(url_for('student_detail', id=id))
            else:
                flash('Error updating student.', 'danger')
                
        # Fetch departments for dropdown
        departments = get_departments()
        return render_template('edit_student.html',
                              student=student_data,
                              departments=departments,
                              is_coordinator=(user_role == 'coordinator'),
                              user_department=user_department)
        
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('students_list'))

@app.route('/students/delete/<int:id>', methods=['POST'])
@admin_required
def delete_student(id):
    try:
        supabase.table('students').delete().eq('id', id).execute()
        flash('Student deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    return redirect(url_for('students_list'))

@app.route('/students/import', methods=['GET', 'POST'])
@admin_required
def import_students():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file uploaded.', 'danger')
            return redirect(url_for('import_students'))
        
        file = request.files['file']
        if file.filename == '':
            flash('No file selected.', 'danger')
            return redirect(url_for('import_students'))
        
        try:
            import csv
            import io
            
            stream = io.StringIO(file.stream.read().decode("UTF8"), newline=None)
            reader = csv.DictReader(stream)
            
            count = 0
            for row in reader:
                student_data = {
                    'student_id': row.get('student_id', row.get('Student ID', '')),
                    'name': row.get('name', row.get('Name', '')),
                    'email': row.get('email', row.get('Email', '')),
                    'phone': row.get('phone', row.get('Phone', '')),
                    'department': row.get('department', row.get('Department', '')),
                    'batch': row.get('batch', row.get('Batch', '')),
                    'section': row.get('section', row.get('Section', '')),
                    'created_at': datetime.now().isoformat()
                }
                
                if student_data['student_id'] and student_data['name']:
                    supabase.table('students').insert(student_data).execute()
                    count += 1
            
            flash(f'Successfully imported {count} students!', 'success')
            
        except Exception as e:
            flash(f'Import error: {str(e)}', 'danger')
        
        return redirect(url_for('students_list'))
    
    return render_template('import_students.html')

# ========================
# ROUTES - DEPARTMENTS
# ========================

@app.route('/departments')
@admin_required
def departments_list():
    try:
        departments = supabase.table('departments').select('*').order('code').execute()
    except:
        departments = {'data': []}
    
    return render_template('departments.html',
                         departments=departments.data if departments.data else [])

@app.route('/departments/add', methods=['POST'])
@admin_required
def add_department():
    code = request.form.get('code', '').strip().upper()
    name = request.form.get('name', '').strip()
    
    if not code or not name:
        flash('Both code and name are required.', 'danger')
        return redirect(url_for('departments_list'))
    
    try:
        # Check if department already exists
        existing = supabase.table('departments').select('id').eq('code', code).execute()
        if existing.data:
            flash(f'Department with code "{code}" already exists.', 'warning')
            return redirect(url_for('departments_list'))
        
        # Insert new department
        result = supabase.table('departments').insert({
            'code': code,
            'name': name
        }).execute()
        
        if result.data:
            flash(f'Department "{code}" added successfully!', 'success')
        else:
            flash('Error adding department.', 'danger')
            
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    
    return redirect(url_for('departments_list'))

@app.route('/departments/delete/<int:id>', methods=['POST'])
@admin_required
def delete_department(id):
    try:
        supabase.table('departments').delete().eq('id', id).execute()
        flash('Department deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    
    return redirect(url_for('departments_list'))

# Helper function to get departments for dropdowns
def get_departments():
    try:
        result = supabase.table('departments').select('code, name').order('code').execute()
        return result.data if result.data else []
    except:
        return []

# ========================
# ROUTES - CRITERIA
# ========================

@app.route('/criteria')
@login_required
def criteria_list():
    try:
        criteria = supabase.table('criteria').select('*').order('id').execute()
    except:
        criteria = {'data': []}
    
    return render_template('criteria.html',
                         criteria=criteria.data if criteria.data else [])

@app.route('/criteria/add', methods=['GET', 'POST'])
@admin_required
def add_criteria():
    if request.method == 'POST':
        try:
            code = request.form.get('code', '').strip()
            
            # Check if code already exists
            existing = supabase.table('criteria').select('id').eq('code', code).execute()
            if existing.data:
                flash(f'Criteria code "{code}" already exists. Please use a different code.', 'danger')
                return render_template('add_criteria.html')
            
            criteria_data = {
                'code': code,
                'name': request.form.get('name'),
                'description': request.form.get('description', ''),
                'evidence_required': request.form.get('evidence_required', ''),
                'max_points': int(request.form.get('max_points', 10)),
                'category': request.form.get('category', ''),
                'created_at': datetime.now().isoformat()
            }
            
            result = supabase.table('criteria').insert(criteria_data).execute()
            
            if result.data:
                flash('Criteria added successfully!', 'success')
                return redirect(url_for('criteria_list'))
            else:
                flash('Error adding criteria.', 'danger')
                
        except Exception as e:
            error_msg = str(e)
            if 'duplicate key' in error_msg or '23505' in error_msg:
                flash('This criteria code already exists. Please use a different code.', 'danger')
            else:
                flash(f'Error: {error_msg}', 'danger')
    
    return render_template('add_criteria.html')

@app.route('/criteria/delete/<int:id>', methods=['POST'])
@admin_required
def delete_criteria(id):
    try:
        supabase.table('criteria').delete().eq('id', id).execute()
        flash('Criteria deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    return redirect(url_for('criteria_list'))

# ========================
# ROUTES - ACTIVITIES MANAGEMENT
# ========================

@app.route('/activities')
@admin_or_coordinator_required
def activities_list():
    try:
        status_filter = request.args.get('status', '')
        department_filter = request.args.get('department', '')
        search_query = request.args.get('search', '').strip().lower()
        page = request.args.get('page', 1, type=int)
        per_page = 10
        
        # Check if user is a coordinator - filter by their department
        user_role = session.get('role')
        user_department = session.get('department', '')
        
        query = supabase.table('activities').select('*, students(name, student_id, department)')
        
        if status_filter:
            query = query.eq('status', status_filter)
        
        activities_result = query.order('created_at', desc=True).execute()
        activities_data = activities_result.data if activities_result.data else []
        
        # If coordinator, filter activities to only their department
        if user_role == 'coordinator' and user_department:
            activities_data = [
                a for a in activities_data 
                if a.get('students') and a['students'].get('department') == user_department
            ]
        # If admin with department filter
        elif department_filter:
            activities_data = [
                a for a in activities_data 
                if a.get('students') and a['students'].get('department') == department_filter
            ]
        
        # Apply search filter
        if search_query:
            activities_data = [
                a for a in activities_data
                if (a.get('students') and (
                    search_query in a['students'].get('name', '').lower() or
                    search_query in a['students'].get('student_id', '').lower()
                )) or
                search_query in a.get('activity_name', '').lower() or
                search_query in a.get('criterion', '').lower()
            ]
        
        # Calculate pagination
        total_activities = len(activities_data)
        total_pages = (total_activities + per_page - 1) // per_page  # Ceiling division
        
        # Slice data for current page
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_activities = activities_data[start_idx:end_idx]
        
        # Fetch criteria for code to name mapping
        criteria_result = supabase.table('criteria').select('code, name').execute()
        criteria_map = {c['code']: c['name'] for c in criteria_result.data} if criteria_result.data else {}
        
        # Fetch departments for filter dropdown
        departments_result = supabase.table('departments').select('code, name').execute()
        departments = departments_result.data if departments_result.data else []
        
    except Exception as e:
        print(f"Error: {e}")
        paginated_activities = []
        criteria_map = {}
        departments = []
        total_pages = 1
        page = 1
        total_activities = 0
    
    return render_template('activities.html',
                         activities=paginated_activities,
                         criteria_map=criteria_map,
                         current_status=status_filter,
                         current_department=department_filter,
                         current_search=search_query,
                         departments=departments,
                         is_coordinator=(user_role == 'coordinator'),
                         user_department=user_department,
                         page=page,
                         total_pages=total_pages,
                         total_activities=total_activities)

@app.route('/activities/verify/<int:id>', methods=['POST'])
@admin_or_coordinator_required
def verify_activity(id):
    try:
        user_role = session.get('role')
        user_department = session.get('department', '')
        
        # If coordinator, verify that this activity belongs to their department
        if user_role == 'coordinator' and user_department:
            activity = supabase.table('activities').select('*, students(department)').eq('id', id).execute()
            if activity.data and activity.data[0].get('students'):
                if activity.data[0]['students'].get('department') != user_department:
                    flash('You can only verify activities from your department.', 'danger')
                    return redirect(url_for('activities_list'))
        
        status = request.form.get('status', 'verified')
        remarks = request.form.get('remarks', '')
        
        update_data = {
            'status': status,
            'remarks': remarks,
            'verified_by': session.get('user_id'),
            'verified_at': datetime.now().isoformat()
        }
        
        supabase.table('activities').update(update_data).eq('id', id).execute()
        flash(f'Activity {status}!', 'success')
        
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    
    return redirect(url_for('activities_list'))

@app.route('/activities/delete/<int:id>', methods=['POST'])
@admin_required
def delete_activity(id):
    try:
        supabase.table('activities').delete().eq('id', id).execute()
        flash('Activity deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    return redirect(url_for('activities_list'))

# ========================
# ROUTES - USER MANAGEMENT
# ========================

@app.route('/users')
@admin_required
def users_list():
    try:
        users = supabase.table('users').select('id, name, email, role, department, created_at').order('created_at', desc=True).execute()
    except:
        users = {'data': []}
    
    return render_template('users.html',
                         users=users.data if users.data else [])

@app.route('/users/add', methods=['GET', 'POST'])
@admin_required
def add_user():
    if request.method == 'POST':
        try:
            user_data = {
                'name': request.form.get('name'),
                'email': request.form.get('email'),
                'password': request.form.get('password'),  # In production, hash this!
                'role': request.form.get('role', 'student'),
                'department': request.form.get('department', ''),
                'created_at': datetime.now().isoformat()
            }
            
            result = supabase.table('users').insert(user_data).execute()
            
            if result.data:
                flash('User added successfully!', 'success')
                return redirect(url_for('users_list'))
            else:
                flash('Error adding user.', 'danger')
                
        except Exception as e:
            flash(f'Error: {str(e)}', 'danger')
    
    # Fetch departments for dropdown
    departments = get_departments()
    return render_template('add_user.html', departments=departments)

@app.route('/users/delete/<int:id>', methods=['POST'])
@admin_required
def delete_user(id):
    try:
        supabase.table('users').delete().eq('id', id).execute()
        flash('User deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    return redirect(url_for('users_list'))

# ========================
# ROUTES - REPORTS
# ========================

@app.route('/reports')
@admin_or_coordinator_required
def reports():
    user_role = session.get('role')
    user_department = session.get('department', '')
    is_coordinator = (user_role == 'coordinator')
    return render_template('reports.html', is_coordinator=is_coordinator, user_department=user_department)

@app.route('/reports/stats')
@admin_or_coordinator_required
def reports_stats():
    """API endpoint for report statistics"""
    try:
        user_role = session.get('role')
        user_department = session.get('department', '')
        
        # Fetch students
        if user_role == 'coordinator' and user_department:
            students_data = supabase.table('students').select('id').eq('department', user_department).execute()
            student_ids = [s['id'] for s in students_data.data] if students_data.data else []
            
            # Fetch activities for those students
            if student_ids:
                activities_data = supabase.table('activities').select('status').in_('student_id', student_ids).execute()
            else:
                activities_data = {'data': []}
        else:
            students_data = supabase.table('students').select('id').execute()
            activities_data = supabase.table('activities').select('status').execute()
        
        total_students = len(students_data.data) if students_data.data else 0
        activities = activities_data.data if hasattr(activities_data, 'data') and activities_data.data else []
        
        verified = sum(1 for a in activities if a.get('status') == 'verified')
        pending = sum(1 for a in activities if a.get('status') == 'pending')
        total_activities = len(activities)
        completion_rate = round(verified / total_activities * 100) if total_activities > 0 else 0
        
        return jsonify({
            'total_students': total_students,
            'verified': verified,
            'pending': pending,
            'completion_rate': completion_rate
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/reports/export')
@admin_or_coordinator_required
def export_report():
    try:
        report_type = request.args.get('type', 'activities')
        export_format = request.args.get('format', 'csv')  # Default to CSV for Excel/Sheets
        
        user_role = session.get('role')
        user_department = session.get('department', '')
        
        if report_type == 'activities':
            if user_role == 'coordinator' and user_department:
                # Get student IDs from coordinator's department
                students_data = supabase.table('students').select('id').eq('department', user_department).execute()
                student_ids = [s['id'] for s in students_data.data] if students_data.data else []
                
                if student_ids:
                    data = supabase.table('activities').select('*, students(name, student_id, department)').in_('student_id', student_ids).execute()
                else:
                    data = {'data': []}
            else:
                data = supabase.table('activities').select('*, students(name, student_id, department)').execute()
            filename = f'activities_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
        elif report_type == 'students':
            if user_role == 'coordinator' and user_department:
                data = supabase.table('students').select('*').eq('department', user_department).execute()
            else:
                data = supabase.table('students').select('*').execute()
            filename = f'students_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
        else:
            data = {'data': []}
            filename = 'report'
        
        records = data.data if data.data else []
        
        if not records:
            flash('No data to export.', 'warning')
            return redirect(url_for('reports'))
        
        # Export as CSV (opens in Excel/Sheets)
        import csv
        import io
        from flask import Response
        
        output = io.StringIO()
        
        if report_type == 'activities':
            # Flatten activities data
            fieldnames = ['id', 'student_name', 'student_id', 'department', 'criteria_name', 'activity_name', 
                         'event_date', 'description', 'evidence_type', 'evidence_link', 'status', 
                         'verified_by', 'verified_at', 'remarks', 'academic_year', 'created_at']
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            
            for record in records:
                student_info = record.get('students', {}) or {}
                row = {
                    'id': record.get('id', ''),
                    'student_name': student_info.get('name', ''),
                    'student_id': student_info.get('student_id', ''),
                    'department': student_info.get('department', ''),
                    'criteria_name': record.get('criteria_name', ''),
                    'activity_name': record.get('activity_name', ''),
                    'event_date': record.get('event_date', ''),
                    'description': record.get('description', ''),
                    'evidence_type': record.get('evidence_type', ''),
                    'evidence_link': record.get('evidence_link', ''),
                    'status': record.get('status', ''),
                    'verified_by': record.get('verified_by', ''),
                    'verified_at': record.get('verified_at', ''),
                    'remarks': record.get('remarks', ''),
                    'academic_year': record.get('academic_year', ''),
                    'created_at': record.get('created_at', '')
                }
                writer.writerow(row)
        else:
            # Students data
            fieldnames = ['id', 'student_id', 'name', 'department', 'email', 'phone', 'profile_picture', 'created_at']
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            
            for record in records:
                row = {field: record.get(field, '') for field in fieldnames}
                writer.writerow(row)
        
        # Return as downloadable CSV file
        csv_data = output.getvalue()
        output.close()
        
        response = Response(
            csv_data,
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment;filename={filename}.csv'}
        )
        return response
        
    except Exception as e:
        flash(f'Export error: {str(e)}', 'danger')
        return redirect(url_for('reports'))

# ========================
# ROUTES - PROFILE
# ========================

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        try:
            update_data = {
                'name': request.form.get('name')
            }
            
            new_password = request.form.get('new_password', '')
            if new_password:
                update_data['password'] = new_password  # In production, hash this!
            
            supabase.table('users').update(update_data).eq('id', session['user_id']).execute()
            
            session['name'] = update_data['name']
            flash('Profile updated successfully!', 'success')
            
        except Exception as e:
            flash(f'Error: {str(e)}', 'danger')
    
    try:
        user = supabase.table('users').select('*').eq('id', session['user_id']).execute()
        user_data = user.data[0] if user.data else {}
    except:
        user_data = {}
    
    return render_template('profile.html', user=user_data)

# ========================
# ERROR HANDLERS
# ========================

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(e):
    return render_template('500.html'), 500

# ========================
# RUN APP
# ========================

if __name__ == '__main__':
    debug_mode = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    port = int(os.getenv('PORT', 5000))
    app.run(debug=debug_mode, host='0.0.0.0', port=port)
