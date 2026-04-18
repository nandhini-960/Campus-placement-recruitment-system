from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session, send_file
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import os
import pandas as pd
import logging
from functools import wraps
import traceback
import re
import PyPDF2
from io import BytesIO
import json

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = 'mca-placement-system-secret-key-2024'

# Session configuration
app.config['SESSION_TYPE'] = 'filesystem'
app.config['SESSION_PERMANENT'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=2)
app.config['SESSION_COOKIE_SECURE'] = False
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_/COOKIE_SAMESITE'] = 'Lax'

# Database configuration
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, 'placement_db')
# app.config['SQLALCHEMY_DATABASE_URI'] = 'mssql+pyodbc://@localhost\\SQLEXPRESS/placement_db1?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes'
app.config['SQLALCHEMY_DATABASE_URI'] = 'mssql+pyodbc://@localhost\\SQLEXPRESS/placement_db?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ECHO'] = False

# File upload configuration
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'static/uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['ALLOWED_EXTENSIONS'] = {'pdf', 'doc', 'docx', 'png', 'jpg', 'jpeg', 'xlsx', 'xls'}

# Create upload folders
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'resumes'), exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'profile_pics'), exist_ok=True)

# Initialize SQLAlchemy
from database import db
from models import *
db.init_app(app)

# ==================== HELPER FUNCTIONS ====================

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def validate_email(email):
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_phone(phone):
    pattern = r'^\d{10}$'
    return re.match(pattern, str(phone)) is not None

def create_notification(user_id, title, message, type='info', link=None):
    try:
        notification = Notification(
            user_id=user_id,
            title=title,
            message=message,
            type=type,
            link=link
        )
        db.session.add(notification)
        db.session.commit()
        logger.info(f"Notification created for user {user_id}: {title}")
        return notification
    except Exception as e:
        logger.error(f"Error creating notification: {e}")
        return None

def create_activity_log(admin_id, action, details, resource_type=None, resource_id=None, ip_address=None):
    try:
        log = AdminActivityLog(
            admin_id=admin_id,
            action=action,
            details=details,
            ip_address=ip_address,
            resource_type=resource_type,
            resource_id=resource_id
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        logger.error(f"Error creating activity log: {e}")
        db.session.rollback()

def extract_text_from_pdf(pdf_path):
    try:
        text = ""
        with open(pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text()
        return text
    except Exception as e:
        logger.error(f"Error extracting text from PDF: {e}")
        return ""

def calculate_ai_score(student, job):
    """
    Advanced AI matching algorithm that considers:
    - Skills match (60%)
    - CGPA (20%)
    - Backlogs (10%)
    - Experience/Projects (10%)
    """
    try:
        score = 0
        
        # Get student profile and skills
        profile = db.session.query(StudentProfile).filter_by(student_id=student.user_id).first()
        student_skills = profile.skills if profile and profile.skills else ""
        job_skills = job.required_skills if job.required_skills else ""
        
        # Skills matching (60% weight)
        if student_skills and job_skills:
            student_skills_list = [s.strip().lower() for s in student_skills.split(',') if s.strip()]
            job_skills_list = [s.strip().lower() for s in job_skills.split(',') if s.strip()]
            
            if job_skills_list:
                matching_skills = set(student_skills_list) & set(job_skills_list)
                match_percentage = (len(matching_skills) / len(job_skills_list)) * 60
                score += match_percentage
                
                # Bonus for high-demand skills
                high_demand = ['python', 'java', 'machine learning', 'aws', 'react', 'sql', 'docker']
                bonus = sum(2 for skill in matching_skills if skill in high_demand)
                score += min(10, bonus)  # Max 10% bonus
        
        # CGPA matching (20% weight)
        if student.cgpa and job.min_cgpa:
            if student.cgpa >= job.min_cgpa:
                cgpa_score = min(20, (student.cgpa / 10) * 20)
                score += cgpa_score
        
        # Backlogs penalty (10% weight)
        if student.backlogs is not None:
            if student.backlogs <= (job.max_backlogs or 0):
                score += 10
            elif student.backlogs <= (job.max_backlogs or 0) + 1:
                score += 5
        
        # Experience/Projects (10% weight)
        if profile:
            if profile.projects:
                project_count = len(profile.projects.split('|'))
                score += min(10, project_count * 2)
            if profile.certifications:
                cert_count = len(profile.certifications.split('|'))
                score += min(5, cert_count)
        
        return round(min(100, score), 2)
        
    except Exception as e:
        logger.error(f"Error calculating AI score: {e}")
        return 50.0

def get_ai_recommendations(job_id, limit=10):
    """
    Get top AI-recommended students for a job
    """
    try:
        job = db.session.query(JobPosting).filter_by(job_id=job_id).first()
        if not job:
            return []
        
        # Get all eligible MCA students
        students = db.session.query(User).filter_by(
            position='Student', 
            department='MCA',
            is_active=True
        ).all()
        
        recommendations = []
        for student in students:
            # Check eligibility
            if job.min_cgpa and (not student.cgpa or student.cgpa < job.min_cgpa):
                continue
            if job.max_backlogs is not None and (student.backlogs or 0) > job.max_backlogs:
                continue
            
            # Calculate AI score
            ai_score = calculate_ai_score(student, job)
            
            # Get profile for skills display
            profile = db.session.query(StudentProfile).filter_by(student_id=student.user_id).first()
            
            recommendations.append({
                'student_id': student.user_id,
                'name': student.name,
                'roll_number': student.id_number,
                'cgpa': student.cgpa,
                'backlogs': student.backlogs or 0,
                'skills': profile.skills if profile else '',
                'ai_score': ai_score,
                'has_resume': profile and profile.resume_path is not None
            })
        
        # Sort by AI score descending
        recommendations.sort(key=lambda x: x['ai_score'], reverse=True)
        
        return recommendations[:limit]
        
    except Exception as e:
        logger.error(f"Error getting AI recommendations: {e}")
        return []

def calculate_student_stats(student_id):
    try:
        applications = db.session.query(Application).filter_by(student_id=student_id).all()
        total_apps = len(applications)
        shortlisted = sum(1 for a in applications if a.status == 'Shortlisted')
        interviews = sum(1 for a in applications if a.status == 'Interview')
        selected = sum(1 for a in applications if a.status == 'Selected')
        rejected = sum(1 for a in applications if a.status == 'Rejected')
        pending = sum(1 for a in applications if a.status in ['Pending', None])
        
        return {
            'applied_jobs': total_apps,
            'shortlisted': shortlisted,
            'interviews': interviews,
            'selected': selected,
            'rejected': rejected,
            'pending': pending,
            'success_rate': round((selected / total_apps * 100) if total_apps > 0 else 0, 1)
        }
    except Exception as e:
        logger.error(f"Error calculating stats: {e}")
        return {
            'applied_jobs': 0, 'shortlisted': 0, 'interviews': 0,
            'selected': 0, 'rejected': 0, 'pending': 0, 'success_rate': 0
        }

def calculate_profile_completion(student, profile):
    if not student:
        return 0
    
    items = [
        profile and profile.resume_path,
        profile and profile.skills,
        profile and profile.projects,
        profile and profile.certifications,
        profile and profile.linkedin_url,
        profile and profile.github_url,
        profile and profile.bio,
        profile and profile.address,
        student.cgpa is not None and student.cgpa > 0,
        student.phone is not None,
        student.profile_pic is not None
    ]
    
    filled = sum(1 for item in items if item)
    total = len(items)
    
    return int((filled / total) * 100) if total > 0 else 0

def init_database():
    """Initialize database with all required data - only runs once"""
    with app.app_context():
        try:
            # Create all tables
            db.create_all()
            logger.info("Database tables created successfully")
            
            # Check if users already exist
            if db.session.query(User).count() > 0:
                logger.info("Database already has users, skipping user creation...")
                return
            
            # Create admin if not exists
            admin = User(
                name='System Administrator',
                id_number='ADMIN001',
                email='admin@mcaplacement.com',
                phone='9999999999',
                position='Admin',
                department='Administration',
                is_admin=True,
                is_active=True
            )
            admin.set_password('admin123')
            db.session.add(admin)
            logger.info("Admin user created")
            
            # Create MCA In-Charge teacher
            teacher = User(
                name='Dr. MCA In-Charge',
                id_number='MCAF001',
                email='mcaincharge@college.edu',
                phone='9876543210',
                position='Teacher',
                department='MCA',
                position_role='MCA In-Charge',
                class_incharge='MCA Final Year',
                is_active=True
            )
            teacher.set_password('MCAF001')
            db.session.add(teacher)
            logger.info("MCA Teacher created")
            
            # Create HR user
            hr = User(
                name='HR Manager',
                id_number='HR001',
                email='hr@techcorp.com',
                phone='9876543211',
                position='HR',
                company_name='TechCorp Solutions',
                company_address='Bangalore, Karnataka',
                is_active=True
            )
            hr.set_password('HR001')
            db.session.add(hr)
            logger.info("HR user created")
            
            db.session.commit()
            
            # Load MCA students from Excel
            load_mca_students_from_excel()
            
            # Create sample jobs
            create_sample_jobs()
            
            # Create sample applications
            create_sample_applications()
            
            logger.info("Database initialization complete")
            
        except Exception as e:
            logger.error(f"Error initializing database: {e}")
            db.session.rollback()
            traceback.print_exc()

def load_mca_students_from_excel():
    """Load MCA students from Excel file and create user accounts"""
    try:
        excel_path = os.path.join(BASE_DIR, 'MCA_Students_dataset.xlsx')
        
        if not os.path.exists(excel_path):
            logger.warning(f"MCA dataset not found at {excel_path}, creating sample data")
            create_sample_mca_students()
            return
        
        df = pd.read_excel(excel_path)
        
        students_added = 0
        users_created = 0
        
        for index, row in df.iterrows():
            # Check if student already exists in MCAStudentData
            existing = db.session.query(MCAStudentData).filter_by(
                roll_number=str(row['Roll Number'])
            ).first()
            
            if not existing:
                student = MCAStudentData(
                    serial_no=int(row['S.No']),
                    name=row['Name'],
                    roll_number=str(row['Roll Number']),
                    email=row['Email'],
                    phone=str(row['Phone Number']),
                    gender=row['Gender'],
                    sem1_marks=float(row['Sem1 Marks']),
                    sem2_marks=float(row['Sem2 Marks']),
                    sem3_marks=float(row['Sem3 Marks']),
                    sem4_marks=float(row['Sem4 Marks']),
                    arrear_count=int(row['Arrear Count']),
                    average_percentage=float(row['Average Percentage']),
                    cgpa=float(row['CGPA'])
                )
                db.session.add(student)
                db.session.flush()
                students_added += 1
                
                # Create user account
                existing_user = db.session.query(User).filter_by(
                    id_number=str(row['Roll Number'])
                ).first()
                
                if not existing_user:
                    user = User(
                        name=row['Name'],
                        id_number=str(row['Roll Number']),
                        email=row['Email'],
                        phone=str(row['Phone Number']),
                        position='Student',
                        department='MCA',
                        year=2,  # MCA is 2 years
                        cgpa=float(row['CGPA']),
                        backlogs=int(row['Arrear Count']),
                        is_active=True
                    )
                    user.set_password(str(row['Roll Number']))
                    db.session.add(user)
                    db.session.flush()
                    users_created += 1
                    
                    # Create profile with default skills based on CGPA
                    profile = StudentProfile(student_id=user.user_id)
                    
                    if float(row['CGPA']) >= 8.5:
                        profile.skills = 'Python, Java, SQL, Data Structures, Algorithms, Machine Learning'
                    elif float(row['CGPA']) >= 7.5:
                        profile.skills = 'Python, Java, SQL, Web Development, Database Management'
                    else:
                        profile.skills = 'Python, SQL, Basic Programming, Communication'
                    
                    db.session.add(profile)
                    
                    # Mark as registered in MCAStudentData
                    student.is_registered = True
        
        db.session.commit()
        logger.info(f"Loaded {students_added} MCA students, created {users_created} user accounts")
        
    except Exception as e:
        logger.error(f"Error loading MCA students: {e}")
        db.session.rollback()
        create_sample_mca_students()

def create_sample_mca_students():
    """Create sample MCA students for testing"""
    try:
        sample_students = [
            {
                'serial_no': 1,
                'name': 'Anitha R',
                'roll_number': 'MCA2026002',
                'email': 'anitha.r@mca.edu',
                'phone': '9876543211',
                'gender': 'Female',
                'sem1_marks': 85,
                'sem2_marks': 88,
                'sem3_marks': 82,
                'sem4_marks': 90,
                'arrear_count': 0,
                'average_percentage': 86.25,
                'cgpa': 8.6,
                'skills': 'Python, Java, SQL, Machine Learning, Django'
            },
            {
                'serial_no': 2,
                'name': 'Bharath K',
                'roll_number': 'MCA2026003',
                'email': 'bharath.k@mca.edu',
                'phone': '9876543212',
                'gender': 'Male',
                'sem1_marks': 78,
                'sem2_marks': 82,
                'sem3_marks': 85,
                'sem4_marks': 80,
                'arrear_count': 1,
                'average_percentage': 81.25,
                'cgpa': 8.1,
                'skills': 'JavaScript, React, Node.js, HTML, CSS, MongoDB'
            },
            {
                'serial_no': 3,
                'name': 'Chenthil M',
                'roll_number': 'MCA2026004',
                'email': 'chenthil.m@mca.edu',
                'phone': '9876543213',
                'gender': 'Male',
                'sem1_marks': 92,
                'sem2_marks': 89,
                'sem3_marks': 94,
                'sem4_marks': 91,
                'arrear_count': 0,
                'average_percentage': 91.5,
                'cgpa': 9.1,
                'skills': 'Python, TensorFlow, PyTorch, Machine Learning, Data Analysis, SQL'
            },
            {
                'serial_no': 4,
                'name': 'Divya S',
                'roll_number': 'MCA2026005',
                'email': 'divya.s@mca.edu',
                'phone': '9876543214',
                'gender': 'Female',
                'sem1_marks': 88,
                'sem2_marks': 86,
                'sem3_marks': 90,
                'sem4_marks': 87,
                'arrear_count': 0,
                'average_percentage': 87.75,
                'cgpa': 8.8,
                'skills': 'Java, Spring Boot, Hibernate, MySQL, AWS, Docker'
            },
            {
                'serial_no': 5,
                'name': 'Ezhil P',
                'roll_number': 'MCA2026006',
                'email': 'ezhil.p@mca.edu',
                'phone': '9876543215',
                'gender': 'Male',
                'sem1_marks': 75,
                'sem2_marks': 79,
                'sem3_marks': 81,
                'sem4_marks': 84,
                'arrear_count': 2,
                'average_percentage': 79.75,
                'cgpa': 8.0,
                'skills': 'C++, Python, SQL, Data Structures, Algorithms'
            }
        ]
        
        for data in sample_students:
            # Check if student already exists
            existing = db.session.query(MCAStudentData).filter_by(
                roll_number=data['roll_number']
            ).first()
            
            if not existing:
                student = MCAStudentData(
                    serial_no=data['serial_no'],
                    name=data['name'],
                    roll_number=data['roll_number'],
                    email=data['email'],
                    phone=data['phone'],
                    gender=data['gender'],
                    sem1_marks=data['sem1_marks'],
                    sem2_marks=data['sem2_marks'],
                    sem3_marks=data['sem3_marks'],
                    sem4_marks=data['sem4_marks'],
                    arrear_count=data['arrear_count'],
                    average_percentage=data['average_percentage'],
                    cgpa=data['cgpa']
                )
                db.session.add(student)
                db.session.flush()
                
                # Create user account
                existing_user = db.session.query(User).filter_by(
                    id_number=data['roll_number']
                ).first()
                
                if not existing_user:
                    user = User(
                        name=data['name'],
                        id_number=data['roll_number'],
                        email=data['email'],
                        phone=data['phone'],
                        position='Student',
                        department='MCA',
                        year=2,
                        cgpa=data['cgpa'],
                        backlogs=data['arrear_count'],
                        is_active=True
                    )
                    user.set_password(data['roll_number'])
                    db.session.add(user)
                    db.session.flush()
                    
                    # Create profile with skills
                    profile = StudentProfile(
                        student_id=user.user_id,
                        skills=data['skills']
                    )
                    db.session.add(profile)
                    
                    student.is_registered = True
        
        db.session.commit()
        logger.info("Sample MCA students created")
        
    except Exception as e:
        logger.error(f"Error creating sample students: {e}")
        db.session.rollback()

def create_sample_jobs():
    """Create sample job postings"""
    try:
        # Get HR user
        hr = db.session.query(User).filter_by(id_number='HR001').first()
        if not hr:
            logger.error("HR user not found")
            return
        
        # Check if jobs already exist
        job_count = db.session.query(JobPosting).filter_by(company_id=hr.user_id).count()
        if job_count > 0:
            logger.info(f"Sample jobs already exist ({job_count})")
            return
        
        jobs = [
            {
                'title': 'Machine Learning Engineer',
                'description': 'Develop and deploy machine learning models for various applications. Work on cutting-edge AI technologies.',
                'type': 'Full Time',
                'location': 'Bangalore',
                'salary': '12-18 LPA',
                'skills': 'Python, Machine Learning, TensorFlow, PyTorch, SQL, AWS, Docker',
                'eligibility': 'MCA with 70% or above. Strong programming and analytical skills.',
                'min_cgpa': 7.0,
                'max_backlogs': 0,
                'openings': 3,
                'deadline': datetime.now() + timedelta(days=30)
            },
            {
                'title': 'Full Stack Developer',
                'description': 'Build responsive web applications using modern frameworks. Work on both frontend and backend.',
                'type': 'Full Time',
                'location': 'Chennai',
                'salary': '10-15 LPA',
                'skills': 'JavaScript, React, Node.js, Python, MongoDB, SQL, HTML, CSS',
                'eligibility': 'MCA with 65% or above. Strong web development skills.',
                'min_cgpa': 6.5,
                'max_backlogs': 1,
                'openings': 5,
                'deadline': datetime.now() + timedelta(days=25)
            },
            {
                'title': 'Data Analyst Intern',
                'description': 'Analyze data, create visualizations, and help make data-driven decisions.',
                'type': 'Internship',
                'location': 'Remote',
                'salary': '25K/month',
                'skills': 'Python, SQL, Excel, Tableau, Data Analysis, Statistics',
                'eligibility': 'MCA students with good analytical skills.',
                'min_cgpa': 6.0,
                'max_backlogs': 2,
                'openings': 8,
                'deadline': datetime.now() + timedelta(days=15)
            },
            {
                'title': 'Cloud Engineer',
                'description': 'Manage cloud infrastructure, implement DevOps practices, and ensure system reliability.',
                'type': 'Full Time',
                'location': 'Hyderabad',
                'salary': '11-16 LPA',
                'skills': 'AWS, Azure, Docker, Kubernetes, Jenkins, Python, Linux',
                'eligibility': 'MCA with cloud computing knowledge and scripting skills.',
                'min_cgpa': 6.5,
                'max_backlogs': 0,
                'openings': 4,
                'deadline': datetime.now() + timedelta(days=20)
            }
        ]
        
        for job_data in jobs:
            job = JobPosting(
                company_id=hr.user_id,
                job_title=job_data['title'],
                job_description=job_data['description'],
                job_type=job_data['type'],
                location=job_data['location'],
                salary_package=job_data['salary'],
                required_skills=job_data['skills'],
                eligibility_criteria=job_data['eligibility'],
                min_cgpa=job_data['min_cgpa'],
                max_backlogs=job_data['max_backlogs'],
                openings=job_data['openings'],
                deadline_date=job_data['deadline'],
                eligible_departments='MCA',
                is_active=True
            )
            db.session.add(job)
        
        db.session.commit()
        logger.info(f"Created {len(jobs)} sample job postings")
        
    except Exception as e:
        logger.error(f"Error creating sample jobs: {e}")
        db.session.rollback()

def create_sample_applications():
    """Create sample applications for testing"""
    try:
        # Get HR user
        hr = db.session.query(User).filter_by(id_number='HR001').first()
        
        # Get students
        students = db.session.query(User).filter_by(
            position='Student', 
            department='MCA', 
            is_active=True
        ).limit(5).all()
        
        # Get jobs
        jobs = db.session.query(JobPosting).filter_by(is_active=True).limit(3).all()
        
        if not students or not jobs:
            logger.warning("No students or jobs found for sample applications")
            return
        
        # Check if applications already exist
        existing_count = db.session.query(Application).count()
        if existing_count > 0:
            logger.info(f"Applications already exist ({existing_count})")
            return
        
        applications_created = 0
        
        for i, student in enumerate(students):
            for j, job in enumerate(jobs[:2]):  # Apply to first 2 jobs
                # Calculate AI score
                ai_score = calculate_ai_score(student, job)
                
                # Determine status based on index
                statuses = ['Pending', 'Shortlisted', 'Interview', 'Selected', 'Rejected']
                status = statuses[(i + j) % len(statuses)]
                
                application = Application(
                    student_id=student.user_id,
                    job_id=job.job_id,
                    status=status,
                    ai_score=ai_score,
                    applied_date=datetime.now() - timedelta(days=i*2)
                )
                db.session.add(application)
                
                # Update job applications count
                job.applications_count = (job.applications_count or 0) + 1
                
                # Create notification for student
                if status == 'Shortlisted':
                    create_notification(
                        student.user_id,
                        'Application Shortlisted',
                        f'Congratulations! You have been shortlisted for {job.job_title} at {hr.company_name if hr else "Company"}.',
                        'success'
                    )
                elif status == 'Interview':
                    create_notification(
                        student.user_id,
                        'Interview Scheduled',
                        f'Your interview for {job.job_title} at {hr.company_name if hr else "Company"} has been scheduled.',
                        'info'
                    )
                elif status == 'Selected':
                    create_notification(
                        student.user_id,
                        'Application Selected',
                        f'Congratulations! You have been selected for {job.job_title} at {hr.company_name if hr else "Company"}!',
                        'success'
                    )
                
                applications_created += 1
        
        db.session.commit()
        logger.info(f"Created {applications_created} sample applications")
        
    except Exception as e:
        logger.error(f"Error creating sample applications: {e}")
        db.session.rollback()



# ==================== DECORATORS ====================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            flash('Please login first!', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not session.get('logged_in'):
                flash('Please login first!', 'warning')
                return redirect(url_for('login'))
            if session.get('position') not in roles and not session.get('admin_logged_in'):
                flash(f'Access denied! Required role: {", ".join(roles)}', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# ==================== PUBLIC ROUTES ====================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')
    
    try:
        id_number = request.form.get('id_number', '').strip()
        password = request.form.get('password', '').strip()
        remember = request.form.get('remember', False)
        
        logger.info(f"Login attempt for ID: {id_number}")
        
        user = db.session.query(User).filter_by(id_number=id_number).first()
        
        if user:
            logger.info(f"User found: {user.name}, position: {user.position}")
            
            if not user.is_active:
                flash('Your account has been deactivated. Please contact admin.', 'danger')
                return redirect(url_for('login'))
            
            if user.check_password(password):
                logger.info(f"Password correct for user: {user.name}")
                
                session.clear()
                session['user_id'] = user.user_id
                session['name'] = user.name
                session['position'] = user.position
                session['email'] = user.email
                session['department'] = user.department
                session['logged_in'] = True
                
                if remember:
                    session.permanent = True
                
                if user.is_admin or user.position == 'Admin':
                    session['admin_logged_in'] = True
                    session['admin_id'] = user.user_id
                    session['admin_name'] = user.name
                
                user.last_login = datetime.now()
                db.session.commit()
                
                # Create login history
                login_history = LoginHistory(
                    user_id=user.user_id,
                    ip_address=request.remote_addr,
                    user_agent=request.user_agent.string
                )
                db.session.add(login_history)
                db.session.commit()
                
                flash(f'Welcome back, {user.name}!', 'success')
                logger.info(f"Login successful: {user.name} ({user.position})")
                
                if user.position == 'Student':
                    return redirect(url_for('student_dashboard'))
                elif user.position == 'Teacher':
                    return redirect(url_for('teacher_dashboard'))
                elif user.position == 'HR':
                    return redirect(url_for('hr_dashboard'))
                elif user.is_admin or user.position == 'Admin':
                    return redirect(url_for('admin_dashboard'))
                else:
                    return redirect(url_for('dashboard'))
            else:
                logger.warning(f"Password incorrect for user: {user.name}")
                flash('Invalid password!', 'danger')
        else:
            logger.warning(f"User not found with ID: {id_number}")
            flash('Invalid ID number!', 'danger')
    except Exception as e:
        logger.error(f"Login error: {e}")
        flash('Login failed. Please try again.', 'danger')
    
    return redirect(url_for('login'))

@app.route('/register', methods=['GET'])
def register_page():
    """Render the registration page with the appropriate form based on user type"""
    user_type = request.args.get('type', 'student')
    return render_template('register.html', user_type=user_type)

@app.route('/register', methods=['POST'])
def register_user():
    """Handle user registration form submission"""
    try:
        # Get form data
        name = request.form.get('name')
        id_number = request.form.get('id_number')
        email = request.form.get('email')
        phone = request.form.get('phone')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        user_type = request.form.get('user_type', 'student')
        
        # Validate required fields
        if not all([name, email, phone, password, confirm_password]):
            flash('All fields are required!', 'danger')
            return redirect(url_for('register_page', type=user_type))
        
        # Validate passwords match
        if password != confirm_password:
            flash('Passwords do not match!', 'danger')
            return redirect(url_for('register_page', type=user_type))
        
        # Validate email format
        if not validate_email(email):
            flash('Invalid email format!', 'danger')
            return redirect(url_for('register_page', type=user_type))
        
        # Validate phone number (10 digits)
        if not validate_phone(phone):
            flash('Phone number must be 10 digits!', 'danger')
            return redirect(url_for('register_page', type=user_type))
        
        # Check if user already exists
        existing = db.session.query(User).filter(
            (User.id_number == id_number) | (User.email == email)
        ).first()
        
        if existing:
            flash('User with this ID or email already exists!', 'danger')
            return redirect(url_for('register_page', type=user_type))
        
        # Create new user based on type
        user = User(
            name=name,
            id_number=id_number,
            email=email,
            phone=phone,
            position=user_type.capitalize(),
            is_active=True
        )
        
        # Set additional fields based on user type
        if user_type == 'student':
            user.department = request.form.get('department', 'MCA')
            user.year = request.form.get('year', 2)
            user.cgpa = request.form.get('cgpa')
            # Check if student exists in MCA dataset
            mca_data = db.session.query(MCAStudentData).filter_by(
                roll_number=id_number
            ).first()
            if mca_data:
                mca_data.is_registered = True
                if not user.cgpa:
                    user.cgpa = mca_data.cgpa
                if not user.department:
                    user.department = 'MCA'
        elif user_type == 'teacher':
            user.department = request.form.get('department')
            user.position_role = request.form.get('position_role')
        elif user_type == 'hr':
            user.company_name = request.form.get('company_name')
            user.company_address = request.form.get('company_address')
            # For HR, use employee_number as id_number if provided
            emp_number = request.form.get('employee_number')
            if emp_number:
                user.id_number = emp_number
        
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        
        # Create profile for student
        if user_type == 'student':
            profile = StudentProfile(student_id=user.user_id)
            db.session.add(profile)
        
        db.session.commit()
        
        # Create welcome notification
        create_notification(
            user.user_id,
            'Welcome to Campus Placement System',
            f'Welcome {name}! Your account has been created successfully.',
            'success'
        )
        
        flash('Registration successful! Please login with your credentials.', 'success')
        return redirect(url_for('login'))
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Registration error: {e}")
        traceback.print_exc()
        flash(f'Registration failed: {str(e)}', 'danger')
        return redirect(url_for('register_page', type=user_type))

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    position = session.get('position')
    
    if position == 'Student':
        return redirect(url_for('student_dashboard'))
    elif position == 'Teacher':
        return redirect(url_for('teacher_dashboard'))
    elif position == 'HR':
        return redirect(url_for('hr_dashboard'))
    elif session.get('admin_logged_in'):
        return redirect(url_for('admin_dashboard'))
    else:
        return redirect(url_for('index'))
    
# Add this route in app.py after the existing student routes

@app.route('/hr/student-profile/<int:student_id>')
@login_required
@role_required('HR')
def hr_view_student_profile(student_id):
    """Allow HR to view student profiles"""
    try:
        hr_id = session['user_id']
        
        # Get student details
        student = db.session.query(User).filter_by(user_id=student_id).first()
        if not student or student.position != 'Student':
            flash('Student not found', 'danger')
            return redirect(url_for('hr_dashboard'))
        
        # Get student profile
        profile = db.session.query(StudentProfile).filter_by(student_id=student_id).first()
        
        # Get MCA data if available
        mca_data = db.session.query(MCAStudentData).filter_by(
            roll_number=student.id_number
        ).first()
        
        # Get student's applications
        applications = db.session.query(Application).filter_by(
            student_id=student_id
        ).all()
        
        app_list = []
        for app in applications:
            job = db.session.query(JobPosting).filter_by(job_id=app.job_id).first()
            app_list.append({
                'job_title': job.job_title if job else 'Unknown',
                'company': job.company.company_name if job and job.company else 'Unknown',
                'applied_date': app.applied_date.strftime('%Y-%m-%d') if app.applied_date else 'N/A',
                'status': app.status or 'Pending',
                'ai_score': app.ai_score
            })
        
        # Get student stats
        stats = {
            'applied_jobs': len(applications),
            'shortlisted': sum(1 for a in applications if a.status == 'Shortlisted'),
            'selected': sum(1 for a in applications if a.status == 'Selected')
        }
        
        return render_template('hr_student_profile.html',
                             student=student,
                             profile=profile,
                             mca_data=mca_data,
                             applications=app_list,
                             stats=stats)
        
    except Exception as e:
        logger.error(f"Error viewing student profile: {e}")
        flash(f'Error loading profile: {str(e)}', 'danger')
        return redirect(url_for('hr_dashboard'))

# ==================== STUDENT ROUTES ====================

@app.route('/student/dashboard')
@login_required
@role_required('Student')
def student_dashboard():
    try:
        student_id = session['user_id']
        student = db.session.query(User).filter_by(user_id=student_id).first()
        profile = db.session.query(StudentProfile).filter_by(student_id=student_id).first()
        
        if not profile:
            profile = StudentProfile(student_id=student_id)
            db.session.add(profile)
            db.session.commit()
        
        stats = calculate_student_stats(student_id)
        profile_completion = calculate_profile_completion(student, profile)
        
        # Get active jobs for MCA students
        current_time = datetime.now()
        jobs = db.session.query(JobPosting).filter_by(is_active=True).filter(
            (JobPosting.deadline_date == None) | (JobPosting.deadline_date > current_time)
        ).all()
        
        mca_jobs = []
        for job in jobs:
            if job.eligible_departments:
                depts = [d.strip() for d in job.eligible_departments.split(',')]
                if 'MCA' in depts or 'All' in depts:
                    mca_jobs.append(job)
        
        # Get student's applications
        applications = db.session.query(Application).filter_by(student_id=student_id).all()
        applied_job_ids = [app.job_id for app in applications]
        
        job_list = []
        for job in mca_jobs:
            deadline_passed = job.deadline_date and job.deadline_date < datetime.now()
            
            can_apply = True
            eligibility_reason = []
            
            if deadline_passed:
                can_apply = False
                eligibility_reason.append("Deadline passed")
            
            if job.min_cgpa and (not student.cgpa or student.cgpa < job.min_cgpa):
                can_apply = False
                eligibility_reason.append(f"Minimum CGPA {job.min_cgpa} required")
            
            if job.max_backlogs is not None and student.backlogs and student.backlogs > job.max_backlogs:
                can_apply = False
                eligibility_reason.append(f"Maximum {job.max_backlogs} backlogs allowed")
            
            job_list.append({
                'job_id': job.job_id,
                'company_name': job.company.company_name if job.company else 'Unknown Company',
                'job_title': job.job_title,
                'salary_package': job.salary_package or 'Not specified',
                'location': job.location or 'Not specified',
                'deadline': job.deadline_date.strftime('%Y-%m-%d') if job.deadline_date else 'No deadline',
                'eligibility': job.eligibility_criteria or 'No specific criteria',
                'applied': job.job_id in applied_job_ids,
                'deadline_passed': deadline_passed,
                'can_apply': can_apply,
                'eligibility_reason': ', '.join(eligibility_reason) if eligibility_reason else '',
                'job_type': job.job_type or 'Full Time',
                'openings': job.openings or 1
            })
        
        app_list = []
        for app in applications:
            job = db.session.query(JobPosting).filter_by(job_id=app.job_id).first()
            company_name = 'Unknown Company'
            if job and job.company:
                company_name = job.company.company_name
            
            app_list.append({
                'application_id': app.application_id,
                'job_title': job.job_title if job else 'Unknown Job',
                'company_name': company_name,
                'applied_date': app.applied_date.strftime('%Y-%m-%d') if app.applied_date else 'N/A',
                'ai_score': app.ai_score or 0,
                'status': app.status or 'Pending'
            })
        
        # Get unread notifications count
        notifications_count = db.session.query(Notification).filter_by(
            user_id=student_id, 
            is_read=False
        ).count()
        
        # Get upcoming interviews
        interviews = []
        interview_rounds = db.session.query(InterviewRound).join(
            Application, InterviewRound.application_id == Application.application_id
        ).filter(
            Application.student_id == student_id,
            InterviewRound.schedule_date >= datetime.now().date()
        ).all()
        
        for interview in interview_rounds:
            app = db.session.query(Application).filter_by(application_id=interview.application_id).first()
            job = db.session.query(JobPosting).filter_by(job_id=app.job_id).first() if app else None
            
            interviews.append({
                'company': job.company.company_name if job and job.company else 'Unknown',
                'position': job.job_title if job else 'Unknown',
                'date': interview.schedule_date.strftime('%Y-%m-%d') if interview.schedule_date else 'TBD',
                'time': interview.schedule_time or 'TBD',
                'round': interview.round_type or f'Round {interview.round_number}',
                'mode': interview.interview_mode or 'Online',
                'location': interview.meeting_link or 'TBD'
            })
        
        return render_template('student_dashboard.html',
                             student=student,
                             profile=profile,
                             jobs=job_list,
                             applications=app_list,
                             interviews=interviews,
                             stats=stats,
                             profile_completion=profile_completion,
                             notifications_count=notifications_count)
    except Exception as e:
        logger.error(f"Error in student_dashboard: {e}")
        flash(f'Error loading dashboard: {str(e)}', 'danger')
        return redirect(url_for('logout'))

@app.route('/student/apply/<int:job_id>', methods=['POST'])
@login_required
@role_required('Student')
def apply_job(job_id):
    try:
        student_id = session['user_id']
        student = db.session.query(User).filter_by(user_id=student_id).first()
        
        # Check if already applied
        existing = db.session.query(Application).filter_by(
            student_id=student_id, 
            job_id=job_id
        ).first()
        
        if existing:
            return jsonify({'success': False, 'error': 'Already applied for this job'}), 400
        
        # Get job details
        job = db.session.query(JobPosting).filter_by(job_id=job_id).first()
        if not job or not job.is_active:
            return jsonify({'success': False, 'error': 'Job not available'}), 400
        
        if job.deadline_date and job.deadline_date < datetime.now():
            return jsonify({'success': False, 'error': 'Application deadline has passed'}), 400
        
        # Check eligibility
        if job.min_cgpa and (not student.cgpa or student.cgpa < job.min_cgpa):
            return jsonify({'success': False, 'error': f'Minimum CGPA {job.min_cgpa} required'}), 400
        
        if job.max_backlogs is not None and (student.backlogs or 0) > job.max_backlogs:
            return jsonify({'success': False, 'error': f'Maximum {job.max_backlogs} backlogs allowed'}), 400
        
        if job.eligible_departments:
            depts = [d.strip() for d in job.eligible_departments.split(',')]
            if 'MCA' not in depts and 'All' not in depts and student.department not in depts:
                return jsonify({'success': False, 'error': 'This job is not for your department'}), 400
        
        # Calculate AI score
        ai_score = calculate_ai_score(student, job)
        
        # Create application
        application = Application(
            student_id=student_id,
            job_id=job_id,
            status='Pending',
            ai_score=ai_score
        )
        
        db.session.add(application)
        job.applications_count = (job.applications_count or 0) + 1
        db.session.commit()
        
        # Create notification for student
        create_notification(
            student_id,
            'Application Submitted',
            f'Applied for {job.job_title} at {job.company.company_name if job.company else "Company"}. AI Score: {ai_score}%',
            'success',
            url_for('student_dashboard')
        )
        
        # Create notification for teacher (MCA In-Charge)
        teacher = db.session.query(User).filter_by(
            position='Teacher', 
            department='MCA',
            position_role='MCA In-Charge'
        ).first()
        
        if teacher:
            create_notification(
                teacher.user_id,
                'New Job Application',
                f'{student.name} applied for {job.job_title} at {job.company.company_name if job.company else "Company"}.',
                'info',
                url_for('teacher_dashboard')
            )
        
        # Log activity
        create_activity_log(
            session.get('admin_id', student_id),
            f"Student {student.name} applied for job {job.job_title}",
            f"Application ID: {application.application_id}, AI Score: {ai_score}%",
            'Application',
            application.application_id,
            request.remote_addr
        )
        
        logger.info(f"Student {student_id} applied for job {job_id} with AI score {ai_score}")
        
        return jsonify({
            'success': True, 
            'message': 'Application submitted successfully!', 
            'ai_score': ai_score
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error applying for job: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/student/update_profile', methods=['POST'])
@login_required
@role_required('Student')
def update_profile():
    try:
        student_id = session['user_id']
        student = db.session.query(User).filter_by(user_id=student_id).first()
        profile = db.session.query(StudentProfile).filter_by(student_id=student_id).first()
        
        if not profile:
            profile = StudentProfile(student_id=student_id)
            db.session.add(profile)
        
        # Update user info
        student.email = request.form.get('email', student.email)
        student.phone = request.form.get('phone', student.phone)
        
        # Update profile
        profile.bio = request.form.get('bio', profile.bio)
        profile.address = request.form.get('address', profile.address)
        profile.linkedin_url = request.form.get('linkedin_url', profile.linkedin_url)
        profile.github_url = request.form.get('github_url', profile.github_url)
        
        # Handle skills (comma separated)
        skills = request.form.get('skills', '')
        if skills:
            profile.skills = skills
        
        # Handle projects
        projects = request.form.get('projects', '')
        if projects:
            profile.projects = projects
        
        # Handle certifications
        certifications = request.form.get('certifications', '')
        if certifications:
            profile.certifications = certifications
        
        db.session.commit()
        
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('student_profile'))
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error updating profile: {e}")
        flash(f'Error updating profile: {str(e)}', 'danger')
        return redirect(url_for('student_profile'))

@app.route('/student/update_skills', methods=['POST'])
@login_required
@role_required('Student')
def update_skills():
    try:
        student_id = session['user_id']
        data = request.get_json()
        
        profile = db.session.query(StudentProfile).filter_by(student_id=student_id).first()
        if not profile:
            profile = StudentProfile(student_id=student_id)
            db.session.add(profile)
        
        profile.skills = data.get('skills', '')
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Skills updated successfully'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error updating skills: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/student/upload_resume', methods=['POST'])
@login_required
@role_required('Student')
def upload_resume():
    try:
        student_id = session['user_id']
        
        if 'resume' not in request.files:
            return jsonify({'success': False, 'error': 'No file uploaded'}), 400
        
        file = request.files['resume']
        if file.filename == '':
            return jsonify({'success': False, 'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'success': False, 'error': 'File type not allowed'}), 400
        
        # Save file
        filename = secure_filename(f"resume_{student_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf")
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'resumes', filename)
        file.save(file_path)
        
        # Update profile
        profile = db.session.query(StudentProfile).filter_by(student_id=student_id).first()
        if not profile:
            profile = StudentProfile(student_id=student_id)
            db.session.add(profile)
        
        profile.resume_path = f"resumes/{filename}"
        
        # Extract skills from resume (simplified)
        try:
            text = extract_text_from_pdf(file_path)
            if text:
                # Simple skill extraction (would be more sophisticated in production)
                common_skills = ['python', 'java', 'javascript', 'sql', 'html', 'css', 
                                'react', 'angular', 'node.js', 'django', 'flask',
                                'machine learning', 'data analysis', 'aws', 'docker', 'git']
                
                extracted = []
                for skill in common_skills:
                    if skill in text.lower():
                        extracted.append(skill.title())
                
                if extracted and profile.skills:
                    existing = [s.strip() for s in profile.skills.split(',')]
                    all_skills = list(set(existing + extracted))
                    profile.skills = ', '.join(all_skills)
                elif extracted:
                    profile.skills = ', '.join(extracted)
        except Exception as e:
            logger.error(f"Error extracting skills from resume: {e}")
        
        db.session.commit()
        
        create_notification(
            student_id,
            'Resume Uploaded',
            'Your resume has been uploaded successfully.',
            'success'
        )
        
        return jsonify({'success': True, 'message': 'Resume uploaded successfully'})
        
    except Exception as e:
        logger.error(f"Error uploading resume: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/student/profile')
@login_required
@role_required('Student')
def student_profile():
    try:
        student_id = session['user_id']
        student = db.session.query(User).filter_by(user_id=student_id).first()
        profile = db.session.query(StudentProfile).filter_by(student_id=student_id).first()
        
        if not profile:
            profile = StudentProfile(student_id=student_id)
            db.session.add(profile)
            db.session.commit()
        
        profile_completion = calculate_profile_completion(student, profile)
        stats = calculate_student_stats(student_id)
        
        # Get MCA data if available
        mca_data = db.session.query(MCAStudentData).filter_by(
            roll_number=student.id_number
        ).first()
        
        return render_template('student_profile.html',
                             student=student,
                             profile=profile,
                             profile_completion=profile_completion,
                             stats=stats,
                             mca_data=mca_data)
    except Exception as e:
        logger.error(f"Error in student_profile: {e}")
        flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('student_dashboard'))

@app.route('/student/notifications')
@login_required
@role_required('Student')
def student_notifications():
    try:
        student_id = session['user_id']
        
        # Mark all as read
        db.session.query(Notification).filter_by(
            user_id=student_id, 
            is_read=False
        ).update({'is_read': True})
        db.session.commit()
        
        notifications = db.session.query(Notification).filter_by(
            user_id=student_id
        ).order_by(Notification.created_at.desc()).all()
        
        return render_template('student_notifications.html', notifications=notifications)
    except Exception as e:
        logger.error(f"Error loading notifications: {e}")
        flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('student_dashboard'))

# ==================== TEACHER ROUTES ====================

@app.route('/teacher/dashboard')
@login_required
@role_required('Teacher')
def teacher_dashboard():
    try:
        teacher_id = session['user_id']
        teacher = db.session.query(User).filter_by(user_id=teacher_id).first()
        
        # Get MCA statistics
        total_mca_students = db.session.query(MCAStudentData).count()
        registered_mca = db.session.query(MCAStudentData).filter_by(is_registered=True).count()
        
        # Get placement statistics
        placed_count = db.session.query(Application).filter_by(
            status='Selected'
        ).join(
            User, Application.student_id == User.user_id
        ).filter(User.department == 'MCA').count()
        
        # Get all MCA students
        students = db.session.query(User).filter_by(
            position='Student', 
            department='MCA', 
            is_active=True
        ).all()
        
        student_list = []
        for student in students:
            mca_data = db.session.query(MCAStudentData).filter_by(
                roll_number=student.id_number
            ).first()
            profile = db.session.query(StudentProfile).filter_by(
                student_id=student.user_id
            ).first()
            
            # Check if placed
            placed = db.session.query(Application).filter_by(
                student_id=student.user_id, 
                status='Selected'
            ).first() is not None
            
            # Get application count
            app_count = db.session.query(Application).filter_by(
                student_id=student.user_id
            ).count()
            
            student_list.append({
                'id': student.user_id,
                'name': student.name,
                'roll_number': student.id_number,
                'email': student.email,
                'cgpa': student.cgpa,
                'backlogs': student.backlogs or 0,
                'placed': placed,
                'has_resume': profile and profile.resume_path is not None,
                'in_dataset': mca_data is not None,
                'applications': app_count
            })
        
        # Get upcoming drives
        upcoming_drives = db.session.query(JobPosting).filter(
            JobPosting.deadline_date >= datetime.now(),
            JobPosting.is_active == True,
            JobPosting.eligible_departments.like('%MCA%')
        ).order_by(JobPosting.deadline_date).limit(5).all()
        
        drives_list = []
        for job in upcoming_drives:
            drives_list.append({
                'company': job.company.company_name if job.company else 'Unknown',
                'date': job.deadline_date.strftime('%Y-%m-%d') if job.deadline_date else 'N/A',
                'position': job.job_title,
                'package': job.salary_package or 'Not specified',
                'applications': job.applications_count or 0
            })
        
        # Get recent applications
        recent_applications = db.session.query(Application).join(
            JobPosting
        ).filter(
            JobPosting.eligible_departments.like('%MCA%')
        ).order_by(Application.applied_date.desc()).limit(10).all()
        
        app_list = []
        for app in recent_applications:
            student = db.session.query(User).filter_by(user_id=app.student_id).first()
            job = db.session.query(JobPosting).filter_by(job_id=app.job_id).first()
            
            if student and job:
                app_list.append({
                    'student_name': student.name,
                    'roll_number': student.id_number,
                    'job_title': job.job_title,
                    'company': job.company.company_name if job.company else 'Unknown',
                    'applied_date': app.applied_date.strftime('%Y-%m-%d'),
                    'status': app.status,
                    'ai_score': app.ai_score
                })
        
        stats = {
            'total_students': total_mca_students,
            'registered_students': registered_mca,
            'placed_students': placed_count,
            'active_companies': db.session.query(User).filter_by(
                position='HR', 
                is_active=True
            ).count(),
            'placement_rate': round((placed_count / len(students) * 100) if students else 0, 1),
            'active_jobs': db.session.query(JobPosting).filter_by(is_active=True).filter(
                JobPosting.eligible_departments.like('%MCA%')
            ).count(),
            'total_applications': db.session.query(Application).join(JobPosting).filter(
                JobPosting.eligible_departments.like('%MCA%')
            ).count()
        }
        
        notifications_count = db.session.query(Notification).filter_by(
            user_id=teacher_id, 
            is_read=False
        ).count()
        
        return render_template('teacher_dashboard.html',
                             teacher=teacher,
                             stats=stats,
                             students=student_list,
                             upcoming_drives=drives_list,
                             recent_applications=app_list,
                             notifications_count=notifications_count)
    except Exception as e:
        logger.error(f"Error in teacher_dashboard: {e}")
        flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('logout'))

@app.route('/teacher/student/<int:student_id>')
@login_required
@role_required('Teacher')
def teacher_view_student(student_id):
    try:
        student = db.session.query(User).filter_by(user_id=student_id).first()
        if not student or student.department != 'MCA':
            flash('Student not found', 'danger')
            return redirect(url_for('teacher_dashboard'))
        
        profile = db.session.query(StudentProfile).filter_by(student_id=student_id).first()
        mca_data = db.session.query(MCAStudentData).filter_by(
            roll_number=student.id_number
        ).first()
        
        applications = db.session.query(Application).filter_by(
            student_id=student_id
        ).all()
        
        app_list = []
        for app in applications:
            job = db.session.query(JobPosting).filter_by(job_id=app.job_id).first()
            app_list.append({
                'job_title': job.job_title if job else 'Unknown',
                'company': job.company.company_name if job and job.company else 'Unknown',
                'applied_date': app.applied_date.strftime('%Y-%m-%d'),
                'status': app.status,
                'ai_score': app.ai_score
            })
        
        # Get marks
        marks = {}
        if mca_data:
            marks_entries = db.session.query(StudentSemesterMarks).filter_by(
                student_data_id=mca_data.data_id
            ).all()
            
            for mark in marks_entries:
                sem = f"semester_{mark.semester}"
                if sem not in marks:
                    marks[sem] = []
                marks[sem].append({
                    'subject': mark.subject_name,
                    'marks': mark.marks_obtained,
                    'total': mark.total_marks,
                    'percentage': mark.percentage,
                    'grade': mark.grade
                })
        
        return render_template('teacher_student_view.html',
                             student=student,
                             profile=profile,
                             mca_data=mca_data,
                             applications=app_list,
                             marks=marks)
    except Exception as e:
        logger.error(f"Error viewing student: {e}")
        flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('teacher_dashboard'))

# ==================== TEACHER MCA MARKS ROUTES ====================

@app.route('/teacher/mca-marks', methods=['GET', 'POST'])
@login_required
@role_required('Teacher')
def teacher_mca_marks():
    try:
        teacher_id = session['user_id']
        teacher = db.session.query(User).filter_by(user_id=teacher_id).first()
        
        # Get all MCA students
        students = db.session.query(MCAStudentData).all()
        
        # Get recent marks entries
        marks_entries = db.session.query(StudentSemesterMarks).order_by(
            StudentSemesterMarks.entered_date.desc()
        ).limit(50).all()
        
        if request.method == 'POST':
            if 'add_single_marks' in request.form:
                # Handle single marks entry
                roll_number = request.form.get('roll_number')
                semester = request.form.get('semester')
                academic_year = request.form.get('academic_year', '2024-2025')
                subjects = request.form.getlist('subject[]')
                marks_obtained = request.form.getlist('marks_obtained[]')
                total_marks = request.form.getlist('total_marks[]')
                
                # Get student data
                student_data = db.session.query(MCAStudentData).filter_by(
                    roll_number=roll_number
                ).first()
                
                if not student_data:
                    flash('Student not found!', 'danger')
                    return redirect(url_for('teacher_mca_marks'))
                
                # Save each subject marks
                for i in range(len(subjects)):
                    if subjects[i] and marks_obtained[i]:
                        marks = float(marks_obtained[i])
                        total = float(total_marks[i]) if i < len(total_marks) else 100
                        percentage = (marks / total) * 100
                        
                        # Calculate grade
                        if percentage >= 90:
                            grade = 'O'
                        elif percentage >= 80:
                            grade = 'A'
                        elif percentage >= 70:
                            grade = 'B'
                        elif percentage >= 60:
                            grade = 'C'
                        elif percentage >= 50:
                            grade = 'D'
                        else:
                            grade = 'F'
                        
                        mark_entry = StudentSemesterMarks(
                            student_data_id=student_data.data_id,
                            semester=int(semester),
                            subject_name=subjects[i],
                            marks_obtained=marks,
                            total_marks=total,
                            percentage=percentage,
                            grade=grade,
                            academic_year=academic_year,
                            entered_by=teacher_id
                        )
                        db.session.add(mark_entry)
                
                db.session.commit()
                flash('Marks added successfully!', 'success')
                
            elif 'marks_file' in request.files:
                # Handle bulk upload
                file = request.files['marks_file']
                semester = request.form.get('semester')
                academic_year = request.form.get('academic_year', '2024-2025')
                
                if file and allowed_file(file.filename):
                    # Save file temporarily
                    filename = secure_filename(file.filename)
                    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    file.save(filepath)
                    
                    try:
                        # Read Excel file
                        df = pd.read_excel(filepath)
                        
                        success_count = 0
                        for _, row in df.iterrows():
                            roll_number = str(row['Roll Number'])
                            subject = row['Subject']
                            marks_obtained = float(row['Marks Obtained'])
                            total_marks = float(row.get('Total Marks', 100))
                            
                            # Get student data
                            student_data = db.session.query(MCAStudentData).filter_by(
                                roll_number=roll_number
                            ).first()
                            
                            if student_data:
                                percentage = (marks_obtained / total_marks) * 100
                                
                                # Calculate grade
                                if percentage >= 90:
                                    grade = 'O'
                                elif percentage >= 80:
                                    grade = 'A'
                                elif percentage >= 70:
                                    grade = 'B'
                                elif percentage >= 60:
                                    grade = 'C'
                                elif percentage >= 50:
                                    grade = 'D'
                                else:
                                    grade = 'F'
                                
                                mark_entry = StudentSemesterMarks(
                                    student_data_id=student_data.data_id,
                                    semester=int(semester),
                                    subject_name=subject,
                                    marks_obtained=marks_obtained,
                                    total_marks=total_marks,
                                    percentage=percentage,
                                    grade=grade,
                                    academic_year=academic_year,
                                    entered_by=teacher_id
                                )
                                db.session.add(mark_entry)
                                success_count += 1
                        
                        db.session.commit()
                        flash(f'Successfully uploaded {success_count} marks entries!', 'success')
                        
                    except Exception as e:
                        db.session.rollback()
                        flash(f'Error processing file: {str(e)}', 'danger')
                    finally:
                        # Clean up temp file
                        if os.path.exists(filepath):
                            os.remove(filepath)
                else:
                    flash('Invalid file format. Please upload Excel file.', 'danger')
            
            return redirect(url_for('teacher_mca_marks'))
        
        return render_template('teacher_mca_marks.html',
                             teacher=teacher,
                             students=students,
                             marks_entries=marks_entries)
    except Exception as e:
        logger.error(f"Error in teacher_mca_marks: {e}")
        flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('teacher_dashboard'))

@app.route('/teacher/mca-marks/student/<int:student_data_id>')
@login_required
@role_required('Teacher')
def get_student_marks(student_data_id):
    try:
        student_data = db.session.query(MCAStudentData).filter_by(
            data_id=student_data_id
        ).first()
        
        if not student_data:
            return jsonify({'success': False, 'error': 'Student not found'})
        
        # Get marks by semester
        marks = db.session.query(StudentSemesterMarks).filter_by(
            student_data_id=student_data_id
        ).all()
        
        marks_by_semester = {}
        for mark in marks:
            sem = mark.semester
            if sem not in marks_by_semester:
                marks_by_semester[sem] = []
            marks_by_semester[sem].append({
                'subject_name': mark.subject_name,
                'marks_obtained': mark.marks_obtained,
                'total_marks': mark.total_marks,
                'percentage': mark.percentage,
                'grade': mark.grade
            })
        
        return jsonify({
            'success': True,
            'data': {
                'student': {
                    'name': student_data.name,
                    'roll_number': student_data.roll_number
                },
                'marks_by_semester': marks_by_semester
            }
        })
    except Exception as e:
        logger.error(f"Error getting student marks: {e}")
        return jsonify({'success': False, 'error': str(e)})

# ==================== TEACHER MCA STUDENT DATA ROUTES ====================

@app.route('/teacher/mca-student-data', methods=['GET', 'POST'])
@login_required
@role_required('Teacher')
def teacher_mca_student_data():
    """View and manage MCA student data"""
    try:
        teacher_id = session['user_id']
        teacher = db.session.query(User).filter_by(user_id=teacher_id).first()
        
        if request.method == 'POST':
            if 'add_single_student' in request.form:
                # Handle single student addition
                name = request.form.get('name')
                roll_number = request.form.get('roll_number')
                email = request.form.get('email')
                phone = request.form.get('phone')
                gender = request.form.get('gender')
                address = request.form.get('address')
                city = request.form.get('city')
                state = request.form.get('state')
                pincode = request.form.get('pincode')
                
                # Check if student already exists
                existing = db.session.query(MCAStudentData).filter_by(
                    roll_number=roll_number
                ).first()
                
                if existing:
                    flash(f'Student with roll number {roll_number} already exists!', 'danger')
                else:
                    # Get max serial number
                    max_serial = db.session.query(db.func.max(MCAStudentData.serial_no)).scalar() or 0
                    
                    student = MCAStudentData(
                        serial_no=max_serial + 1,
                        name=name,
                        roll_number=roll_number,
                        email=email,
                        phone=phone,
                        gender=gender,
                        address=address,
                        city=city,
                        state=state,
                        pincode=pincode,
                        uploaded_by=teacher_id
                    )
                    db.session.add(student)
                    db.session.commit()
                    flash(f'Student {name} added successfully!', 'success')
            
            elif 'student_data_file' in request.files:
                # Handle bulk upload
                file = request.files['student_data_file']
                
                if file and allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    file.save(filepath)
                    
                    try:
                        df = pd.read_excel(filepath)
                        
                        success_count = 0
                        for _, row in df.iterrows():
                            # Check if student already exists
                            existing = db.session.query(MCAStudentData).filter_by(
                                roll_number=str(row['Roll Number'])
                            ).first()
                            
                            if not existing:
                                student = MCAStudentData(
                                    serial_no=int(row.get('S.No', success_count + 1)),
                                    name=row['Name'],
                                    roll_number=str(row['Roll Number']),
                                    email=row.get('Email', ''),
                                    phone=str(row.get('Phone Number', '')),
                                    gender=row.get('Gender', ''),
                                    address=row.get('Address', ''),
                                    city=row.get('City', ''),
                                    state=row.get('State', ''),
                                    pincode=str(row.get('Pincode', '')),
                                    uploaded_by=teacher_id
                                )
                                db.session.add(student)
                                success_count += 1
                        
                        db.session.commit()
                        flash(f'Successfully added {success_count} students!', 'success')
                        
                    except Exception as e:
                        db.session.rollback()
                        flash(f'Error processing file: {str(e)}', 'danger')
                    finally:
                        if os.path.exists(filepath):
                            os.remove(filepath)
                else:
                    flash('Invalid file format. Please upload Excel file.', 'danger')
            
            return redirect(url_for('teacher_mca_student_data'))
        
        # Get all MCA student data
        students = db.session.query(MCAStudentData).order_by(MCAStudentData.serial_no).all()
        
        total_students = len(students)
        registered_count = db.session.query(MCAStudentData).filter_by(is_registered=True).count()
        
        return render_template('teacher_mca_student_data.html',
                             teacher=teacher,
                             students=students,
                             total_students=total_students,
                             registered_count=registered_count)
    except Exception as e:
        logger.error(f"Error in teacher_mca_student_data: {e}")
        flash(f'Error loading student data: {str(e)}', 'danger')
        return redirect(url_for('teacher_dashboard'))

@app.route('/teacher/mca-student/edit/<int:student_id>', methods=['POST'])
@login_required
@role_required('Teacher')
def edit_mca_student(student_id):
    try:
        student = db.session.query(MCAStudentData).filter_by(data_id=student_id).first()
        if not student:
            return jsonify({'success': False, 'error': 'Student not found'})
        
        data = request.get_json()
        
        student.name = data.get('name', student.name)
        student.email = data.get('email', student.email)
        student.phone = data.get('phone', student.phone)
        student.gender = data.get('gender', student.gender)
        student.address = data.get('address', student.address)
        student.city = data.get('city', student.city)
        student.state = data.get('state', student.state)
        student.pincode = data.get('pincode', student.pincode)
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Student updated successfully'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error editing student: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/teacher/mca-student/delete/<int:student_id>', methods=['POST'])
@login_required
@role_required('Teacher')
def delete_mca_student(student_id):
    try:
        student = db.session.query(MCAStudentData).filter_by(data_id=student_id).first()
        if not student:
            return jsonify({'success': False, 'error': 'Student not found'})
        
        # Check if student is registered
        if student.is_registered:
            return jsonify({'success': False, 'error': 'Cannot delete registered student. Deactivate user account first.'})
        
        # Delete related marks first
        db.session.query(StudentSemesterMarks).filter_by(
            student_data_id=student_id
        ).delete()
        
        db.session.delete(student)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Student deleted successfully'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error deleting student: {e}")
        return jsonify({'success': False, 'error': str(e)})

# ==================== HR ROUTES ====================

@app.route('/hr/dashboard')
@login_required
@role_required('HR')
def hr_dashboard():
    try:
        hr_id = session['user_id']
        hr = db.session.query(User).filter_by(user_id=hr_id).first()
        
        # Get all job postings for this HR
        job_postings = db.session.query(JobPosting).filter_by(
            company_id=hr_id
        ).order_by(JobPosting.posted_date.desc()).all()
        
        # Calculate stats
        active_jobs_count = 0
        total_applications = 0
        shortlisted_count = 0
        selected_count = 0
        pending_count = 0
        
        for job in job_postings:
            if job.is_active:
                active_jobs_count += 1
            
            applications = db.session.query(Application).filter_by(job_id=job.job_id).all()
            job_app_count = len(applications)
            total_applications += job_app_count
            shortlisted_count += len([a for a in applications if a.status == 'Shortlisted'])
            selected_count += len([a for a in applications if a.status == 'Selected'])
            pending_count += len([a for a in applications if a.status in ['Pending', None]])
            
            # Update job applications count if needed
            if job.applications_count != job_app_count:
                job.applications_count = job_app_count
        
        db.session.commit()
        
        stats = {
            'active_jobs': active_jobs_count,
            'total_applications': total_applications,
            'shortlisted': shortlisted_count,
            'selected': selected_count,
            'pending': pending_count
        }
        
        # Format active jobs for display
        active_jobs = []
        for job in job_postings:
            if job.is_active:
                applications = db.session.query(Application).filter_by(job_id=job.job_id).all()
                deadline_passed = job.deadline_date and job.deadline_date < datetime.now()
                
                # Get eligible departments as list
                depts = []
                if job.eligible_departments:
                    depts = [d.strip() for d in job.eligible_departments.split(',') if d.strip()]
                
                # Calculate application progress
                app_count = len(applications)
                target_apps = job.openings * 10 if job.openings else 50
                progress = min(100, int((app_count / target_apps) * 100)) if target_apps > 0 else 0
                
                # Get AI recommendations for this job
                ai_recs = get_ai_recommendations(job.job_id, 3)
                
                active_jobs.append({
                    'id': job.job_id,
                    'title': job.job_title,
                    'location': job.location or 'Not specified',
                    'applications': app_count,
                    'target': target_apps,
                    'progress': progress,
                    'package': job.salary_package or 'Not specified',
                    'deadline': job.deadline_date.strftime('%Y-%m-%d') if job.deadline_date else 'No deadline',
                    'deadline_passed': deadline_passed,
                    'job_type': job.job_type or 'Full Time',
                    'departments': depts,
                    'ai_recommendations': ai_recs
                })
        
        # Get recent applications
        recent_applications = []
        all_apps = db.session.query(Application).join(JobPosting).filter(
            JobPosting.company_id == hr_id
        ).order_by(Application.applied_date.desc()).limit(10).all()
        
        for app in all_apps:
            student = db.session.query(User).filter_by(user_id=app.student_id).first()
            job = db.session.query(JobPosting).filter_by(job_id=app.job_id).first()
            profile = db.session.query(StudentProfile).filter_by(student_id=app.student_id).first()
            
            if student and job:
                # Determine match score color
                score_color = 'success'
                if app.ai_score:
                    if app.ai_score < 60:
                        score_color = 'danger'
                    elif app.ai_score < 75:
                        score_color = 'warning'
                
                recent_applications.append({
                    'id': app.application_id,
                    'student_name': student.name,
                    'roll_number': student.id_number,
                    'department': student.department or 'MCA',
                    'job_title': job.job_title,
                    'applied_date': app.applied_date.strftime('%Y-%m-%d'),
                    'status': app.status or 'Pending',
                    'ai_score': app.ai_score or 0,
                    'score_color': score_color,
                    'has_resume': profile and profile.resume_path is not None,
                    'skills': profile.skills if profile else ''
                })
        
        # Get overall AI recommendations (top students across all jobs)
        all_recommendations = []
        all_mca_students = db.session.query(User).filter_by(
            position='Student', 
            department='MCA', 
            is_active=True
        ).limit(20).all()
        
        for student in all_mca_students[:5]:
            profile = db.session.query(StudentProfile).filter_by(student_id=student.user_id).first()
            
            if profile:
                # Calculate average match score with active jobs
                total_score = 0
                job_count = 0
                for job in job_postings[:3]:
                    if job.is_active:
                        score = calculate_ai_score(student, job)
                        total_score += score
                        job_count += 1
                
                avg_score = total_score / job_count if job_count > 0 else 75
                
                # Get top skills
                skills_list = [s.strip() for s in (profile.skills or '').split(',')][:4]
                
                all_recommendations.append({
                    'student_id': student.user_id,
                    'name': student.name,
                    'roll_number': student.id_number,
                    'cgpa': student.cgpa or 0,
                    'skills': ', '.join(skills_list),
                    'match_score': round(avg_score, 1)
                })
        
        # Get today's interviews
        today_interviews = []
        today_date = datetime.now().date()
        
        interview_rounds = db.session.query(InterviewRound).join(
            Application, InterviewRound.application_id == Application.application_id
        ).join(
            JobPosting, Application.job_id == JobPosting.job_id
        ).filter(
            JobPosting.company_id == hr_id,
            InterviewRound.schedule_date == today_date
        ).order_by(InterviewRound.schedule_time).all()
        
        for interview in interview_rounds:
            app = db.session.query(Application).filter_by(
                application_id=interview.application_id
            ).first()
            student = db.session.query(User).filter_by(user_id=app.student_id).first() if app else None
            job = db.session.query(JobPosting).filter_by(job_id=app.job_id).first() if app else None
            
            if student and job:
                today_interviews.append({
                    'student_name': student.name,
                    'roll_number': student.id_number,
                    'job_title': job.job_title,
                    'round': interview.round_type or f'Round {interview.round_number}',
                    'time': interview.schedule_time or 'TBD',
                    'interviewer': interview.interviewer or 'TBD',
                    'mode': interview.interview_mode or 'Online',
                    'link': interview.meeting_link or '#'
                })
        
        notifications_count = db.session.query(Notification).filter_by(
            user_id=hr_id, 
            is_read=False
        ).count()
        
        return render_template('hr_dashboard.html',
                             hr=hr,
                             stats=stats,
                             active_jobs=active_jobs,
                             recent_applications=recent_applications,
                             ai_recommendations=all_recommendations,
                             today_interviews=today_interviews,
                             notifications_count=notifications_count)
    except Exception as e:
        logger.error(f"Error in hr_dashboard: {e}")
        flash(f'Error loading dashboard: {str(e)}', 'danger')
        return redirect(url_for('logout'))

@app.route('/hr/post_job', methods=['POST'])
@login_required
@role_required('HR')
def hr_post_job():
    try:
        hr_id = session['user_id']
        
        # Get data from request
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data received'}), 400
        
        # Extract data with proper defaults
        job_title = data.get('title', '').strip()
        job_description = data.get('description', '').strip()
        job_type = data.get('job_type', 'Full Time')
        location = data.get('location', '').strip()
        salary_package = data.get('salary_package', '').strip()
        required_skills = data.get('required_skills', '').strip()
        openings = int(data.get('openings', 1))
        deadline_str = data.get('deadline', '')
        eligible_departments = data.get('eligible_departments', 'MCA')
        
        # Eligibility criteria
        min_cgpa = data.get('min_cgpa')
        if min_cgpa:
            min_cgpa = float(min_cgpa)
        else:
            min_cgpa = None
            
        max_backlogs = int(data.get('max_backlogs', 0))
        eligibility_criteria = data.get('eligibility_criteria', '').strip()
        
        # Additional fields
        requirements_list = data.get('requirements', [])
        preferred_skills = data.get('preferred_skills', '')
        send_notifications = data.get('send_notifications', True)
        
        # Validate required fields
        if not job_title:
            return jsonify({'success': False, 'error': 'Job title is required'}), 400
        if not job_description:
            return jsonify({'success': False, 'error': 'Job description is required'}), 400
        if not location:
            return jsonify({'success': False, 'error': 'Location is required'}), 400
        if not salary_package:
            return jsonify({'success': False, 'error': 'Salary package is required'}), 400
        if not required_skills:
            return jsonify({'success': False, 'error': 'Required skills are required'}), 400
        
        # Build complete eligibility criteria
        full_eligibility = []
        if eligibility_criteria:
            full_eligibility.append(eligibility_criteria)
        
        if requirements_list:
            full_eligibility.append("\nAdditional Requirements:")
            for req in requirements_list:
                if req.strip():
                    full_eligibility.append(f"• {req.strip()}")
        
        if preferred_skills:
            full_eligibility.append(f"\nPreferred Skills: {preferred_skills}")
        
        if min_cgpa is not None:
            full_eligibility.append(f"\nMinimum CGPA Required: {min_cgpa}")
        
        full_eligibility.append(f"\nMaximum Backlogs Allowed: {max_backlogs}")
        
        eligibility_text = '\n'.join(full_eligibility) if full_eligibility else ''
        
        # Parse deadline
        deadline_date = None
        if deadline_str:
            try:
                deadline_date = datetime.strptime(deadline_str, '%Y-%m-%d')
            except ValueError:
                return jsonify({'success': False, 'error': 'Invalid deadline format'}), 400
        
        # Get HR user
        hr_user = db.session.query(User).filter_by(user_id=hr_id).first()
        if not hr_user:
            return jsonify({'success': False, 'error': 'HR user not found'}), 404
        
        # Create job posting
        job = JobPosting(
            company_id=hr_id,
            job_title=job_title,
            job_description=job_description,
            job_type=job_type,
            location=location,
            salary_package=salary_package,
            required_skills=required_skills,
            eligibility_criteria=eligibility_text,
            min_cgpa=min_cgpa,
            max_backlogs=max_backlogs,
            openings=openings,
            deadline_date=deadline_date,
            eligible_departments=eligible_departments,
            is_active=True,
            posted_date=datetime.now(),
            applications_count=0
        )
        
        db.session.add(job)
        db.session.flush()  # Get job ID
        db.session.commit()
        
        logger.info(f"Job posted: {job_title} (ID: {job.job_id}) by HR {hr_id}")
        
        # Send notifications to eligible students
        notification_count = 0
        if send_notifications:
            try:
                # Parse departments
                dept_list = [d.strip() for d in eligible_departments.split(',') if d.strip()]
                
                # Query eligible students
                query = db.session.query(User).filter_by(
                    position='Student',
                    is_active=True
                )
                
                if 'All' not in dept_list:
                    query = query.filter(User.department.in_(dept_list))
                
                eligible_students = query.all()
                
                for student in eligible_students:
                    # Check CGPA eligibility
                    if min_cgpa and (not student.cgpa or student.cgpa < min_cgpa):
                        continue
                    
                    # Check backlogs eligibility
                    if max_backlogs and (student.backlogs or 0) > max_backlogs:
                        continue
                    
                    create_notification(
                        student.user_id,
                        'New Job Opportunity',
                        f'{job_title} at {hr_user.company_name or "Company"} - Apply by {deadline_str}',
                        'info',
                        url_for('student_dashboard')
                    )
                    notification_count += 1
                
                # Notify MCA In-Charge
                teacher = db.session.query(User).filter_by(
                    position='Teacher',
                    department='MCA',
                    position_role='MCA In-Charge'
                ).first()
                
                if teacher:
                    create_notification(
                        teacher.user_id,
                        'New Job Posted',
                        f'{job_title} posted by {hr_user.company_name or "Company"} - {notification_count} students notified',
                        'info',
                        url_for('teacher_dashboard')
                    )
                
                logger.info(f"Sent notifications to {notification_count} students")
                
            except Exception as notif_error:
                logger.error(f"Error sending notifications: {notif_error}")
                # Don't fail the job posting if notifications fail
        
        # Log activity
        create_activity_log(
            hr_id,
            f"Posted new job: {job_title}",
            f"Job ID: {job.job_id}, Department: {eligible_departments}",
            'JobPosting',
            job.job_id,
            request.remote_addr
        )
        
        return jsonify({
            'success': True,
            'message': 'Job posted successfully!',
            'job_id': job.job_id,
            'notification_count': notification_count
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error posting job: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/hr/applications/<int:job_id>')
@login_required
@role_required('HR')
def hr_applications(job_id):
    try:
        hr_id = session['user_id']
        job = db.session.query(JobPosting).filter_by(job_id=job_id).first()
        
        if not job or job.company_id != hr_id:
            flash('Unauthorized access!', 'danger')
            return redirect(url_for('hr_dashboard'))
        
        # Get all applications for this job
        applications = db.session.query(Application).filter_by(
            job_id=job_id
        ).order_by(Application.ai_score.desc(), Application.applied_date.desc()).all()
        
        app_list = []
        for app in applications:
            student = db.session.query(User).filter_by(user_id=app.student_id).first()
            profile = db.session.query(StudentProfile).filter_by(student_id=app.student_id).first() if student else None
            mca_data = db.session.query(MCAStudentData).filter_by(
                roll_number=student.id_number
            ).first() if student else None
            
            if student:
                app_list.append({
                    'application_id': app.application_id,
                    'student': student,
                    'profile': profile,
                    'mca_data': mca_data,
                    'applied_date': app.applied_date,
                    'status': app.status or 'Pending',
                    'ai_score': app.ai_score,
                    'hr_notes': app.hr_notes
                })
        
        # Get AI recommendations for this job
        recommendations = get_ai_recommendations(job_id, 10)
        
        return render_template('hr_applications.html', 
                             job=job, 
                             applications=app_list,
                             recommendations=recommendations)
    except Exception as e:
        logger.error(f"Error viewing applications: {e}")
        flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('hr_dashboard'))

@app.route('/hr/update_application_status', methods=['POST'])
@login_required
@role_required('HR')
def update_application_status():
    try:
        hr_id = session['user_id']
        data = request.get_json()
        
        application_id = data.get('application_id')
        status = data.get('status')
        notes = data.get('notes', '')
        
        application = db.session.query(Application).filter_by(
            application_id=application_id
        ).first()
        
        if not application:
            return jsonify({'success': False, 'error': 'Application not found'}), 404
        
        job = db.session.query(JobPosting).filter_by(job_id=application.job_id).first()
        if not job or job.company_id != hr_id:
            return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
        student = db.session.query(User).filter_by(user_id=application.student_id).first()
        
        old_status = application.status
        application.status = status
        application.hr_notes = notes
        application.reviewed_by = hr_id
        application.reviewed_date = datetime.now()
        
        # If shortlisted, create interview round
        if status == 'Shortlisted' and old_status != 'Shortlisted':
            # Create datetime object instead of date
            interview_date = datetime.now() + timedelta(days=7)
            
            interview = InterviewRound(
                application_id=application_id,
                round_number=application.current_round or 1,
                round_type='Technical Round 1',
                schedule_date=interview_date,
                schedule_time='10:00 AM',
                interviewer='HR Team',
                interview_mode='Online'
            )
            db.session.add(interview)
            
            # Update current round
            application.current_round = (application.current_round or 1) + 1
        
        db.session.commit()
        
        # Create notification for student
        notification_message = ''
        notification_type = 'info'
        
        if status == 'Shortlisted':
            notification_message = f'Congratulations! You have been shortlisted for {job.job_title} at {job.company.company_name if job.company else "Company"}. Interview details will be shared soon.'
            notification_type = 'success'
        elif status == 'Rejected':
            notification_message = f'Your application for {job.job_title} at {job.company.company_name if job.company else "Company"} was not selected. Keep applying for other opportunities.'
            notification_type = 'warning'
        elif status == 'Interview':
            notification_message = f'Your interview for {job.job_title} at {job.company.company_name if job.company else "Company"} has been scheduled. Check your dashboard for details.'
            notification_type = 'info'
        elif status == 'Selected':
            notification_message = f'Congratulations! You have been selected for {job.job_title} at {job.company.company_name if job.company else "Company"}! Further instructions will be shared soon.'
            notification_type = 'success'
        
        if notification_message:
            create_notification(
                application.student_id,
                f'Application {status}',
                notification_message,
                notification_type,
                url_for('student_dashboard')
            )
        
        # Notify teacher about shortlisted/selected students
        if status in ['Shortlisted', 'Selected']:
            teacher = db.session.query(User).filter_by(
                position='Teacher', 
                department='MCA',
                position_role='MCA In-Charge'
            ).first()
            
            if teacher:
                create_notification(
                    teacher.user_id,
                    f'Student {status}',
                    f'{student.name} has been {status.lower()} for {job.job_title} at {job.company.company_name if job.company else "Company"}.',
                    notification_type,
                    url_for('teacher_dashboard')
                )
        
        # Log activity
        create_activity_log(
            session.get('admin_id', hr_id),
            f"Updated application status to {status}",
            f"Application ID: {application_id}, Student: {student.name if student else 'Unknown'}",
            'Application',
            application_id,
            request.remote_addr
        )
        
        logger.info(f"Application {application_id} status changed from {old_status} to {status}")
        
        return jsonify({'success': True, 'message': 'Application status updated'})
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error updating application: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/hr/schedule_interview', methods=['POST'])
@login_required
@role_required('HR')
def schedule_interview():
    try:
        hr_id = session['user_id']
        data = request.get_json()
        
        application_id = data.get('application_id')
        round_number = data.get('round_number', 1)
        round_type = data.get('round_type', 'Technical Interview')
        schedule_date = datetime.strptime(data.get('schedule_date'), '%Y-%m-%d')
        schedule_time = data.get('schedule_time')
        interviewer = data.get('interviewer', '')
        interview_mode = data.get('interview_mode', 'Online')
        meeting_link = data.get('meeting_link', '')
        
        application = db.session.query(Application).filter_by(
            application_id=application_id
        ).first()
        
        if not application:
            return jsonify({'success': False, 'error': 'Application not found'}), 404
        
        job = db.session.query(JobPosting).filter_by(job_id=application.job_id).first()
        if not job or job.company_id != hr_id:
            return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
        interview = InterviewRound(
            application_id=application_id,
            round_number=round_number,
            round_type=round_type,
            schedule_date=schedule_date,
            schedule_time=schedule_time,
            interviewer=interviewer,
            interview_mode=interview_mode,
            meeting_link=meeting_link
        )
        
        db.session.add(interview)
        
        # Update application status if needed
        if application.status != 'Interview':
            application.status = 'Interview'
        
        db.session.commit()
        
        # Notify student
        student = db.session.query(User).filter_by(user_id=application.student_id).first()
        create_notification(
            application.student_id,
            'Interview Scheduled',
            f'Your {round_type} for {job.job_title} is scheduled on {schedule_date.strftime("%Y-%m-%d")} at {schedule_time}.',
            'info',
            url_for('student_dashboard')
        )
        
        # Notify teacher
        teacher = db.session.query(User).filter_by(
            position='Teacher', 
            department='MCA',
            position_role='MCA In-Charge'
        ).first()
        
        if teacher:
            create_notification(
                teacher.user_id,
                'Interview Scheduled',
                f'{student.name if student else "Student"} has an interview for {job.job_title} on {schedule_date.strftime("%Y-%m-%d")}.',
                'info',
                url_for('teacher_dashboard')
            )
        
        return jsonify({'success': True, 'message': 'Interview scheduled successfully'})
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error scheduling interview: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/hr/close_job/<int:job_id>', methods=['POST'])
@login_required
@role_required('HR')
def close_job(job_id):
    try:
        hr_id = session['user_id']
        job = db.session.query(JobPosting).filter_by(job_id=job_id).first()
        
        if not job or job.company_id != hr_id:
            return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
        job.is_active = False
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Job closed successfully'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error closing job: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
    
@app.route('/api/job_recommendations/<int:job_id>')
@login_required
def api_job_recommendations(job_id):
    try:
        recommendations = get_ai_recommendations(job_id, 10)
        return jsonify(recommendations)
    except Exception as e:
        logger.error(f"Error getting job recommendations: {e}")
        return jsonify({'error': str(e)}), 500
        
# ==================== ADMIN ROUTES ====================

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if not session.get('admin_logged_in'):
        flash('Admin access required!', 'danger')
        return redirect(url_for('login'))
    
    try:
        # Get real stats from database
        stats = {
            'total_users': db.session.query(User).count(),
            'active_students': db.session.query(User).filter_by(
                position='Student', 
                is_active=True
            ).count(),
            'mca_students': db.session.query(MCAStudentData).count(),
            'registered_mca': db.session.query(MCAStudentData).filter_by(is_registered=True).count(),
            'active_teachers': db.session.query(User).filter_by(
                position='Teacher', 
                is_active=True
            ).count(),
            'active_hr': db.session.query(User).filter_by(
                position='HR', 
                is_active=True
            ).count(),
            'active_jobs': db.session.query(JobPosting).filter_by(is_active=True).count(),
            'total_applications': db.session.query(Application).count(),
            'shortlisted_applications': db.session.query(Application).filter_by(
                status='Shortlisted'
            ).count(),
            'interview_applications': db.session.query(Application).filter_by(
                status='Interview'
            ).count(),
            'selected_students': db.session.query(Application).filter_by(
                status='Selected'
            ).count(),
            'rejected_applications': db.session.query(Application).filter_by(
                status='Rejected'
            ).count()
        }
        
        # Get all users
        users = db.session.query(User).order_by(User.created_at.desc()).limit(50).all()
        user_list = []
        for user in users:
            user_list.append({
                'user_id': user.user_id,
                'name': user.name,
                'id_number': user.id_number,
                'email': user.email,
                'phone': user.phone,
                'position': user.position,
                'department': user.department,
                'company_name': user.company_name,
                'is_active': user.is_active,
                'is_admin': user.is_admin,
                'last_login': user.last_login.strftime('%Y-%m-%d %H:%M') if user.last_login else 'Never',
                'created_at': user.created_at.strftime('%Y-%m-%d') if user.created_at else 'Unknown'
            })
        
        # Get recent activity
        recent_activity = []
        logs = db.session.query(AdminActivityLog).order_by(
            AdminActivityLog.timestamp.desc()
        ).limit(20).all()
        
        for log in logs:
            admin = db.session.query(User).filter_by(user_id=log.admin_id).first()
            recent_activity.append({
                'action': log.action,
                'details': log.details,
                'user': admin.name if admin else 'System',
                'time': log.timestamp.strftime('%H:%M:%S'),
                'date': log.timestamp.strftime('%Y-%m-%d'),
                'ip': log.ip_address or 'Unknown',
                'resource_type': log.resource_type or '-',
                'resource_id': log.resource_id or '-'
            })
        
        # Get recent applications
        recent_apps = db.session.query(Application).order_by(
            Application.applied_date.desc()
        ).limit(10).all()
        
        app_list = []
        for app in recent_apps:
            student = db.session.query(User).filter_by(user_id=app.student_id).first()
            job = db.session.query(JobPosting).filter_by(job_id=app.job_id).first()
            
            app_list.append({
                'id': app.application_id,
                'student_name': student.name if student else 'Unknown',
                'student_id': student.id_number if student else 'Unknown',
                'job_title': job.job_title if job else 'Unknown',
                'company': job.company.company_name if job and job.company else 'Unknown',
                'applied_date': app.applied_date.strftime('%Y-%m-%d') if app.applied_date else 'Unknown',
                'status': app.status or 'Pending',
                'ai_score': app.ai_score
            })
        
        return render_template('admin_panel.html',
                             admin={'name': session.get('admin_name', 'Administrator')},
                             stats=stats,
                             users=user_list,
                             recent_activity=recent_activity,
                             recent_applications=app_list)
    except Exception as e:
        logger.error(f"Error in admin_dashboard: {e}")
        flash(f'Error loading admin dashboard: {str(e)}', 'danger')
        return redirect(url_for('admin_logout'))

@app.route('/admin/user/toggle_active/<int:user_id>', methods=['POST'])
@login_required
def toggle_user_active(user_id):
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    try:
        user = db.session.query(User).filter_by(user_id=user_id).first()
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        if user.user_id == session.get('admin_id'):
            return jsonify({'success': False, 'error': 'Cannot deactivate yourself'}), 400
        
        user.is_active = not user.is_active
        db.session.commit()
        
        # Log activity
        create_activity_log(
            session['admin_id'],
            f"{'Deactivated' if not user.is_active else 'Activated'} user",
            f"User: {user.name} ({user.id_number})",
            'User',
            user_id,
            request.remote_addr
        )
        
        return jsonify({
            'success': True, 
            'message': f'User {"deactivated" if not user.is_active else "activated"} successfully'
        })
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error toggling user active: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/admin/user/toggle_admin/<int:user_id>', methods=['POST'])
@login_required
def toggle_user_admin(user_id):
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    try:
        user = db.session.query(User).filter_by(user_id=user_id).first()
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        if user.user_id == session.get('admin_id'):
            return jsonify({'success': False, 'error': 'Cannot change your own admin status'}), 400
        
        user.is_admin = not user.is_admin
        db.session.commit()
        
        # Log activity
        create_activity_log(
            session['admin_id'],
            f"{'Granted' if user.is_admin else 'Revoked'} admin privileges",
            f"User: {user.name} ({user.id_number})",
            'User',
            user_id,
            request.remote_addr
        )
        
        return jsonify({
            'success': True, 
            'message': f'Admin privileges {"granted" if user.is_admin else "revoked"} successfully'
        })
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error toggling user admin: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/admin/user/reset_password/<int:user_id>', methods=['POST'])
@login_required
def reset_user_password(user_id):
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    try:
        user = db.session.query(User).filter_by(user_id=user_id).first()
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        # Generate new password (use ID number)
        new_password = user.id_number
        user.set_password(new_password)
        db.session.commit()
        
        # Log activity
        create_activity_log(
            session['admin_id'],
            "Reset password",
            f"User: {user.name} ({user.id_number})",
            'User',
            user_id,
            request.remote_addr
        )
        
        return jsonify({
            'success': True, 
            'message': 'Password reset successfully',
            'new_password': new_password
        })
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error resetting password: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/admin/user/delete/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    try:
        user = db.session.query(User).filter_by(user_id=user_id).first()
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        if user.user_id == session.get('admin_id'):
            return jsonify({'success': False, 'error': 'Cannot delete yourself'}), 400
        
        # Log activity before deletion
        create_activity_log(
            session['admin_id'],
            "Deleted user",
            f"User: {user.name} ({user.id_number})",
            'User',
            user_id,
            request.remote_addr
        )
        
        # Delete related records
        db.session.query(Notification).filter_by(user_id=user_id).delete()
        db.session.query(LoginHistory).filter_by(user_id=user_id).delete()
        
        if user.position == 'Student':
            db.session.query(StudentProfile).filter_by(student_id=user_id).delete()
            db.session.query(Application).filter_by(student_id=user_id).delete()
        
        db.session.delete(user)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'User deleted successfully'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error deleting user: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/admin/add_user', methods=['POST'])
@login_required
def admin_add_user():
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403
    
    try:
        data = request.get_json()
        
        name = data.get('name')
        id_number = data.get('id_number')
        email = data.get('email')
        phone = data.get('phone')
        position = data.get('position')
        password = data.get('password')
        department = data.get('department')
        company_name = data.get('company_name')
        position_role = data.get('position_role')
        is_admin = data.get('is_admin', False)
        
        if not all([name, id_number, email, phone, position, password]):
            return jsonify({'success': False, 'error': 'Missing required fields'}), 400
        
        existing = db.session.query(User).filter(
            (User.id_number == id_number) | (User.email == email)
        ).first()
        
        if existing:
            return jsonify({'success': False, 'error': 'User with this ID or email already exists'}), 400
        
        user = User(
            name=name,
            id_number=id_number,
            email=email,
            phone=phone,
            position=position,
            department=department,
            company_name=company_name,
            position_role=position_role,
            is_admin=is_admin,
            is_active=True
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        
        # Create profile for student
        if position == 'Student':
            profile = StudentProfile(student_id=user.user_id)
            db.session.add(profile)
        
        db.session.commit()
        
        # Log activity
        create_activity_log(
            session['admin_id'],
            "Created user",
            f"User: {name} ({id_number}) - {position}",
            'User',
            user.user_id,
            request.remote_addr
        )
        
        return jsonify({'success': True, 'message': 'User created successfully'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error adding user: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/admin/logs')
@login_required
def admin_logs():
    if not session.get('admin_logged_in'):
        flash('Admin access required!', 'danger')
        return redirect(url_for('login'))
    
    try:
        logs = db.session.query(AdminActivityLog).order_by(
            AdminActivityLog.timestamp.desc()
        ).all()
        
        log_list = []
        for log in logs:
            admin = db.session.query(User).filter_by(user_id=log.admin_id).first()
            log_list.append({
                'log_id': log.log_id,
                'admin_name': admin.name if admin else 'System',
                'action': log.action,
                'details': log.details,
                'ip_address': log.ip_address,
                'resource_type': log.resource_type,
                'resource_id': log.resource_id,
                'timestamp': log.timestamp.strftime('%Y-%m-%d %H:%M:%S') if log.timestamp else 'Unknown'
            })
        
        return render_template('admin_logs.html', logs=log_list)
    except Exception as e:
        logger.error(f"Error loading logs: {e}")
        flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/export_data/<data_type>')
@login_required
def export_data(data_type):
    if not session.get('admin_logged_in'):
        flash('Admin access required!', 'danger')
        return redirect(url_for('login'))
    
    try:
        if data_type == 'users':
            users = db.session.query(User).all()
            data = []
            for user in users:
                data.append({
                    'User ID': user.user_id,
                    'Name': user.name,
                    'ID Number': user.id_number,
                    'Email': user.email,
                    'Phone': user.phone,
                    'Position': user.position,
                    'Department': user.department,
                    'Company': user.company_name,
                    'Active': user.is_active,
                    'Admin': user.is_admin,
                    'Created': user.created_at.strftime('%Y-%m-%d') if user.created_at else '',
                    'Last Login': user.last_login.strftime('%Y-%m-%d') if user.last_login else ''
                })
            
            df = pd.DataFrame(data)
            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='Users')
            output.seek(0)
            
            return send_file(
                output,
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                as_attachment=True,
                download_name=f'users_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
            )
        
        elif data_type == 'applications':
            apps = db.session.query(Application).all()
            data = []
            for app in apps:
                student = db.session.query(User).filter_by(user_id=app.student_id).first()
                job = db.session.query(JobPosting).filter_by(job_id=app.job_id).first()
                
                data.append({
                    'Application ID': app.application_id,
                    'Student': student.name if student else 'Unknown',
                    'Roll Number': student.id_number if student else 'Unknown',
                    'Job Title': job.job_title if job else 'Unknown',
                    'Company': job.company.company_name if job and job.company else 'Unknown',
                    'Applied Date': app.applied_date.strftime('%Y-%m-%d') if app.applied_date else '',
                    'Status': app.status,
                    'AI Score': app.ai_score,
                    'Reviewed': app.reviewed_date.strftime('%Y-%m-%d') if app.reviewed_date else ''
                })
            
            df = pd.DataFrame(data)
            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='Applications')
            output.seek(0)
            
            return send_file(
                output,
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                as_attachment=True,
                download_name=f'applications_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
            )
        
        else:
            flash('Invalid data type', 'danger')
            return redirect(url_for('admin_dashboard'))
            
    except Exception as e:
        logger.error(f"Error exporting data: {e}")
        flash(f'Error exporting data: {str(e)}', 'danger')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/logout')
def admin_logout():
    session.clear()
    flash('Admin logged out successfully!', 'info')
    return redirect(url_for('index'))

# ==================== API ROUTES ====================

@app.route('/api/jobs')
def api_jobs():
    try:
        jobs = db.session.query(JobPosting).filter_by(is_active=True).all()
        mca_jobs = []
        
        for job in jobs:
            if job.eligible_departments:
                depts = [d.strip() for d in job.eligible_departments.split(',')]
                if 'MCA' in depts or 'All' in depts:
                    job_dict = job.to_dict()
                    job_dict['applications_count'] = db.session.query(Application).filter_by(
                        job_id=job.job_id
                    ).count()
                    mca_jobs.append(job_dict)
        
        return jsonify(mca_jobs)
    except Exception as e:
        logger.error(f"API jobs error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/mca-students')
def api_mca_students():
    try:
        students = db.session.query(MCAStudentData).all()
        return jsonify([s.to_dict() for s in students])
    except Exception as e:
        logger.error(f"API MCA students error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/mca-stats')
def api_mca_stats():
    try:
        stats = {
            'total_mca_students': db.session.query(MCAStudentData).count(),
            'registered_mca': db.session.query(MCAStudentData).filter_by(is_registered=True).count(),
            'mca_jobs': db.session.query(JobPosting).filter(
                JobPosting.eligible_departments.like('%MCA%')
            ).count(),
            'mca_applications': db.session.query(Application).join(JobPosting).filter(
                JobPosting.eligible_departments.like('%MCA%')
            ).count(),
            'mca_shortlisted': db.session.query(Application).filter_by(
                status='Shortlisted'
            ).join(JobPosting).filter(
                JobPosting.eligible_departments.like('%MCA%')
            ).count(),
            'mca_selected': db.session.query(Application).filter_by(
                status='Selected'
            ).join(JobPosting).filter(
                JobPosting.eligible_departments.like('%MCA%')
            ).count()
        }
        return jsonify(stats)
    except Exception as e:
        logger.error(f"API stats error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/student/<int:student_id>')
def api_student(student_id):
    try:
        student = db.session.query(User).filter_by(user_id=student_id).first()
        if not student:
            return jsonify({'error': 'Student not found'}), 404
        
        profile = db.session.query(StudentProfile).filter_by(student_id=student_id).first()
        mca_data = db.session.query(MCAStudentData).filter_by(
            roll_number=student.id_number
        ).first()
        
        data = student.to_dict()
        if profile:
            data['profile'] = profile.to_dict()
        if mca_data:
            data['mca_data'] = mca_data.to_dict()
        
        return jsonify(data)
    except Exception as e:
        logger.error(f"API student error: {e}")
        return jsonify({'error': str(e)}), 500

# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    db.session.rollback()
    logger.error(f"500 error: {e}")
    return render_template('500.html'), 500

# ==================== INIT ====================

if __name__ == '__main__':
    print("\n" + "="*60)
    print("MCA PLACEMENT SYSTEM - COMPLETE WORKING APPLICATION")
    print("="*60)
    print(f"Version: 6.0.3 (Added Registration Routes)")
    print(f"Database: SQL Server Express at: DESKTOP-V4R4BI1\\SQLEXPRESS/placement_DB")
    print("="*60)
    
    # Initialize database (only runs once)
    with app.app_context():
        init_database()
        
        # Verify users were created
        users = db.session.query(User).all()
        print(f"\nUsers in database: {len(users)}")
        for user in users:
            print(f"  - {user.name} ({user.id_number}) - {user.position}")
    
    print("\n" + "="*60)
    print("LOGIN CREDENTIALS")
    print("="*60)
    print("  Admin:     ADMIN001 / admin123")
    print("  Teacher:   MCAF001 / MCAF001")
    print("  HR:        HR001 / HR001")
    print("  Students:  [Roll Number] / [Roll Number]")
    print("             MCA2026002 / MCA2026002 (Anitha R)")
    print("             MCA2026003 / MCA2026003 (Bharath K)")
    print("             MCA2026004 / MCA2026004 (Chenthil M)")
    print("             MCA2026005 / MCA2026005 (Divya S)")
    print("             MCA2026006 / MCA2026006 (Ezhil P)")
    print("="*60)
    print(f"\n🚀 Server starting at: http://localhost:5000")
    print("="*60)
    
    app.run(debug=True, host='localhost', port=5000)