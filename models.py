from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from database import db

class User(db.Model):
    __tablename__ = 'users'
    
    user_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    id_number = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    phone = db.Column(db.String(15))
    position = db.Column(db.String(50), nullable=False)  # Student, Teacher, HR, Admin
    password_hash = db.Column(db.String(255), nullable=False)
    
    # Student fields
    department = db.Column(db.String(100))
    year = db.Column(db.Integer)
    cgpa = db.Column(db.Float)
    backlogs = db.Column(db.Integer, default=0)
    profile_pic = db.Column(db.String(500))
    
    # Teacher fields
    position_role = db.Column(db.String(100))  # Principal, HOD, MCA In-Charge, etc.
    class_incharge = db.Column(db.String(100))
    
    # HR fields
    company_name = db.Column(db.String(200))
    company_address = db.Column(db.String(500))
    
    # Common fields
    college_name = db.Column(db.String(200), default='ABC Engineering College')
    is_active = db.Column(db.Boolean, default=True)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Relationships
    applications = db.relationship('Application', foreign_keys='Application.student_id', backref='student', lazy='dynamic')
    job_postings = db.relationship('JobPosting', foreign_keys='JobPosting.company_id', backref='company', lazy='dynamic')
    profile = db.relationship('StudentProfile', backref='student_user', uselist=False)
    notifications = db.relationship('Notification', backref='user', lazy='dynamic')
    login_history = db.relationship('LoginHistory', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'user_id': self.user_id,
            'name': self.name,
            'id_number': self.id_number,
            'email': self.email,
            'phone': self.phone,
            'position': self.position,
            'department': self.department,
            'year': self.year,
            'cgpa': self.cgpa,
            'backlogs': self.backlogs,
            'company_name': self.company_name,
            'is_active': self.is_active,
            'is_admin': self.is_admin,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None
        }


class LoginHistory(db.Model):
    __tablename__ = 'login_history'
    
    log_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    login_time = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(500))
    
    def to_dict(self):
        return {
            'log_id': self.log_id,
            'user_id': self.user_id,
            'login_time': self.login_time.isoformat() if self.login_time else None,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent
        }


class MCAStudentData(db.Model):
    __tablename__ = 'mca_student_data'
    
    data_id = db.Column(db.Integer, primary_key=True)
    serial_no = db.Column(db.Integer)
    name = db.Column(db.String(100), nullable=False)
    roll_number = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100))
    phone = db.Column(db.String(15))
    gender = db.Column(db.String(10))
    
    # Address fields
    address = db.Column(db.String(500))
    city = db.Column(db.String(100))
    state = db.Column(db.String(100))
    pincode = db.Column(db.String(10))
    
    # Marks (4 semesters for MCA - 2 years)
    sem1_marks = db.Column(db.Float)
    sem2_marks = db.Column(db.Float)
    sem3_marks = db.Column(db.Float)
    sem4_marks = db.Column(db.Float)
    
    # Calculated fields
    arrear_count = db.Column(db.Integer, default=0)
    average_percentage = db.Column(db.Float)
    cgpa = db.Column(db.Float)
    
    # Status
    is_registered = db.Column(db.Boolean, default=False)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    uploader = db.relationship('User', foreign_keys=[uploaded_by])
    marks = db.relationship('StudentSemesterMarks', backref='student_data', lazy='dynamic')
    
    def to_dict(self):
        return {
            'data_id': self.data_id,
            'serial_no': self.serial_no,
            'name': self.name,
            'roll_number': self.roll_number,
            'email': self.email,
            'phone': self.phone,
            'gender': self.gender,
            'sem1_marks': self.sem1_marks,
            'sem2_marks': self.sem2_marks,
            'sem3_marks': self.sem3_marks,
            'sem4_marks': self.sem4_marks,
            'arrear_count': self.arrear_count,
            'average_percentage': self.average_percentage,
            'cgpa': self.cgpa,
            'is_registered': self.is_registered
        }


class StudentSemesterMarks(db.Model):
    __tablename__ = 'student_semester_marks'
    
    mark_id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=True)
    student_data_id = db.Column(db.Integer, db.ForeignKey('mca_student_data.data_id'))
    semester = db.Column(db.Integer, nullable=False)
    subject_name = db.Column(db.String(100))
    marks_obtained = db.Column(db.Float)
    total_marks = db.Column(db.Float, default=100)
    percentage = db.Column(db.Float)
    grade = db.Column(db.String(5))
    academic_year = db.Column(db.String(20))
    entered_by = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    entered_date = db.Column(db.DateTime, default=datetime.utcnow)
    remarks = db.Column(db.String(500))
    
    # Relationships
    student = db.relationship('User', foreign_keys=[student_id])
    entered_by_user = db.relationship('User', foreign_keys=[entered_by])
    
    def to_dict(self):
        return {
            'mark_id': self.mark_id,
            'student_id': self.student_id,
            'semester': self.semester,
            'subject_name': self.subject_name,
            'marks_obtained': self.marks_obtained,
            'total_marks': self.total_marks,
            'percentage': self.percentage,
            'grade': self.grade,
            'academic_year': self.academic_year,
            'entered_date': self.entered_date.isoformat() if self.entered_date else None
        }


class StudentProfile(db.Model):
    __tablename__ = 'student_profiles'
    
    profile_id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), unique=True)
    resume_path = db.Column(db.String(500))
    skills = db.Column(db.Text)  # Comma separated
    projects = db.Column(db.Text)
    certifications = db.Column(db.Text)
    linkedin_url = db.Column(db.String(200))
    github_url = db.Column(db.String(200))
    bio = db.Column(db.Text)
    address = db.Column(db.String(500))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'profile_id': self.profile_id,
            'student_id': self.student_id,
            'resume_path': self.resume_path,
            'skills': self.skills,
            'projects': self.projects,
            'certifications': self.certifications,
            'linkedin_url': self.linkedin_url,
            'github_url': self.github_url,
            'bio': self.bio,
            'address': self.address,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


class JobPosting(db.Model):
    __tablename__ = 'job_postings'
    
    job_id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    job_title = db.Column(db.String(200), nullable=False)
    job_description = db.Column(db.Text)
    job_type = db.Column(db.String(50), default='Full Time')
    location = db.Column(db.String(200))
    salary_package = db.Column(db.String(100))
    required_skills = db.Column(db.Text)
    eligibility_criteria = db.Column(db.Text)
    min_cgpa = db.Column(db.Float)
    max_backlogs = db.Column(db.Integer, default=0)
    openings = db.Column(db.Integer, default=1)
    eligible_departments = db.Column(db.String(500))  # Comma separated
    posted_date = db.Column(db.DateTime, default=datetime.utcnow)
    deadline_date = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    applications_count = db.Column(db.Integer, default=0)
    
    # Relationships
    applications = db.relationship('Application', backref='job', lazy='dynamic', cascade='all, delete-orphan')
    interview_rounds = db.relationship('InterviewRound', secondary='applications', viewonly=True)
    
    def to_dict(self):
        return {
            'job_id': self.job_id,
            'company_id': self.company_id,
            'company_name': self.company.company_name if self.company else 'Unknown',
            'job_title': self.job_title,
            'job_description': self.job_description,
            'job_type': self.job_type,
            'location': self.location,
            'salary_package': self.salary_package,
            'required_skills': self.required_skills,
            'eligibility_criteria': self.eligibility_criteria,
            'min_cgpa': self.min_cgpa,
            'max_backlogs': self.max_backlogs,
            'openings': self.openings,
            'eligible_departments': self.eligible_departments,
            'posted_date': self.posted_date.isoformat() if self.posted_date else None,
            'deadline_date': self.deadline_date.isoformat() if self.deadline_date else None,
            'is_active': self.is_active,
            'applications_count': self.applications_count
        }


class Application(db.Model):
    __tablename__ = 'applications'
    
    application_id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    job_id = db.Column(db.Integer, db.ForeignKey('job_postings.job_id'))
    applied_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(50), default='Pending')  # Pending, Shortlisted, Interview, Selected, Rejected
    ai_score = db.Column(db.Float)
    hr_notes = db.Column(db.Text)
    current_round = db.Column(db.Integer, default=1)
    total_rounds = db.Column(db.Integer, default=1)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    reviewed_date = db.Column(db.DateTime)
    
    # Relationships
    reviewer = db.relationship('User', foreign_keys=[reviewed_by])
    interview_rounds = db.relationship('InterviewRound', backref='application', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'application_id': self.application_id,
            'student_id': self.student_id,
            'student_name': self.student.name if self.student else 'Unknown',
            'job_id': self.job_id,
            'job_title': self.job.job_title if self.job else 'Unknown',
            'applied_date': self.applied_date.isoformat() if self.applied_date else None,
            'status': self.status,
            'ai_score': self.ai_score,
            'hr_notes': self.hr_notes
        }


class InterviewRound(db.Model):
    __tablename__ = 'interview_rounds'
    
    round_id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('applications.application_id'))
    round_number = db.Column(db.Integer)
    round_type = db.Column(db.String(100))
    schedule_date = db.Column(db.DateTime)
    schedule_time = db.Column(db.String(20))
    interviewer = db.Column(db.String(100))
    interview_mode = db.Column(db.String(50))  # Online, Offline, Telephonic
    meeting_link = db.Column(db.String(500))
    feedback = db.Column(db.Text)
    score = db.Column(db.Float)
    passed = db.Column(db.Boolean)
    remarks = db.Column(db.Text)
    
    def to_dict(self):
        return {
            'round_id': self.round_id,
            'application_id': self.application_id,
            'round_number': self.round_number,
            'round_type': self.round_type,
            'schedule_date': self.schedule_date.isoformat() if self.schedule_date else None,
            'schedule_time': self.schedule_time,
            'interviewer': self.interviewer,
            'feedback': self.feedback,
            'score': self.score,
            'passed': self.passed
        }


class Notification(db.Model):
    __tablename__ = 'notifications'
    
    notification_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    title = db.Column(db.String(200))
    message = db.Column(db.Text)
    type = db.Column(db.String(50))  # info, success, warning, danger
    link = db.Column(db.String(500))
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'notification_id': self.notification_id,
            'user_id': self.user_id,
            'title': self.title,
            'message': self.message,
            'type': self.type,
            'link': self.link,
            'is_read': self.is_read,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class EmailLog(db.Model):
    __tablename__ = 'email_logs'
    
    email_id = db.Column(db.Integer, primary_key=True)
    recipient_email = db.Column(db.String(200))
    recipient_name = db.Column(db.String(100))
    subject = db.Column(db.String(500))
    body = db.Column(db.Text)
    sent_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(50))  # Sent, Failed
    error_message = db.Column(db.Text)
    
    def to_dict(self):
        return {
            'email_id': self.email_id,
            'recipient_email': self.recipient_email,
            'subject': self.subject,
            'sent_date': self.sent_date.isoformat() if self.sent_date else None,
            'status': self.status
        }


class AdminActivityLog(db.Model):
    __tablename__ = 'admin_activity_logs'
    
    log_id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    action = db.Column(db.String(200))
    details = db.Column(db.Text)
    ip_address = db.Column(db.String(45))
    resource_type = db.Column(db.String(50))
    resource_id = db.Column(db.Integer)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    admin = db.relationship('User', foreign_keys=[admin_id])
    
    def to_dict(self):
        return {
            'log_id': self.log_id,
            'admin_id': self.admin_id,
            'action': self.action,
            'details': self.details,
            'ip_address': self.ip_address,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None
        }


class PlacementDrive(db.Model):
    __tablename__ = 'placement_drives'
    
    drive_id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    drive_name = db.Column(db.String(200))
    drive_date = db.Column(db.DateTime)
    location = db.Column(db.String(200))
    eligible_departments = db.Column(db.String(500))
    min_cgpa = db.Column(db.Float)
    max_backlogs = db.Column(db.Integer, default=0)
    description = db.Column(db.Text)
    status = db.Column(db.String(50), default='Upcoming')  # Upcoming, Ongoing, Completed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    company = db.relationship('User', foreign_keys=[company_id])
    
    def to_dict(self):
        return {
            'drive_id': self.drive_id,
            'company_id': self.company_id,
            'drive_name': self.drive_name,
            'drive_date': self.drive_date.isoformat() if self.drive_date else None,
            'location': self.location,
            'eligible_departments': self.eligible_departments,
            'min_cgpa': self.min_cgpa,
            'max_backlogs': self.max_backlogs,
            'description': self.description,
            'status': self.status
        }