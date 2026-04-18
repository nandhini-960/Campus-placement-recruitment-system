import os
from datetime import timedelta

class Config:
    # Flask Configuration
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-secret-key-here'
    
    # Database Configuration (SQL Server)   
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
    'mssql+pyodbc://@localhost\\SQLEXPRESS/placement_db1?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_recycle': 280,
        'pool_pre_ping': True,
    }
    
    # Session Configuration
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    SESSION_COOKIE_SECURE = False  # Set to True in production with HTTPS
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # File Upload Configuration
    UPLOAD_FOLDER = 'static/uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'png', 'jpg', 'jpeg'}
    
    # Email Configuration
    MAIL_SERVER = os.environ.get('MAIL_SERVER') or 'smtp.gmail.com'
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS') or True
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME') or 'placement@college.edu'
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD') or 'your-email-password'
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER') or 'placement@college.edu'
    
    # AI/ML Configuration
    ML_MODEL_PATH = 'ml_model/trained_model.pkl'
    RESUME_PARSER_API_KEY = os.environ.get('RESUME_PARSER_API_KEY') or ''
    
    # College Information
    COLLEGE_NAME = "ABC Engineering College"
    COLLEGE_ADDRESS = "123 College Road, City, State - 123456"
    COLLEGE_PHONE = "+91 1234567890"
    COLLEGE_EMAIL = "placement@college.edu"
    
    # Placement Officer Details
    PLACEMENT_OFFICER_NAME = "Dr. John Smith"
    PLACEMENT_OFFICER_EMAIL = "placement.officer@college.edu"
    PLACEMENT_OFFICER_PHONE = "+91 9876543210"
    
    # Academic Settings
    MIN_CGPA_FOR_PLACEMENT = 6.0
    MAX_BACKLOGS_ALLOWED = 0
    ACADEMIC_YEAR = "2024-2025"
    
    # Job Application Settings
    MAX_APPLICATIONS_PER_STUDENT = 10
    JOB_POSTING_EXPIRY_DAYS = 30
    APPLICATION_DEADLINE_EXTENSION = 7  # days
    
    # Interview Settings
    INTERVIEW_SLOT_DURATION = 30  # minutes
    MAX_INTERVIEWS_PER_DAY = 20
    INTERVIEW_PREPARATION_TIME = 15  # minutes between interviews
    
    # Notification Settings
    EMAIL_NOTIFICATIONS_ENABLED = True
    SMS_NOTIFICATIONS_ENABLED = False
    PUSH_NOTIFICATIONS_ENABLED = False
    
    # Security Settings
    PASSWORD_MIN_LENGTH = 8
    PASSWORD_COMPLEXITY = True  # Requires special characters
    LOGIN_ATTEMPTS_LIMIT = 5
    ACCOUNT_LOCKOUT_TIME = 15  # minutes
    
    # Logging Configuration
    LOG_LEVEL = 'INFO'
    LOG_FILE = 'logs/app.log'
    MAX_LOG_SIZE = 10 * 1024 * 1024  # 10MB
    LOG_BACKUP_COUNT = 5
    
    # Performance Settings
    CACHE_TYPE = 'simple'
    CACHE_DEFAULT_TIMEOUT = 300
    COMPRESS_MIMETYPES = ['text/html', 'text/css', 'application/json']
    COMPRESS_LEVEL = 6
    COMPRESS_MIN_SIZE = 500
    
    # API Keys (if needed for external services)
    GOOGLE_MAPS_API_KEY = os.environ.get('GOOGLE_MAPS_API_KEY') or ''
    LINKEDIN_API_KEY = os.environ.get('LINKEDIN_API_KEY') or ''
    
    # Feature Flags
    ENABLE_AI_RECOMMENDATIONS = True
    ENABLE_RESUME_PARSING = True
    ENABLE_VIDEO_INTERVIEWS = False
    ENABLE_ONLINE_TESTS = False
    ENABLE_ANALYTICS_DASHBOARD = True
    
    # Department Configuration
    DEPARTMENTS = [
        'Computer Science',
        'Information Technology',
        'Electronics',
        'Mechanical',
        'Civil',
        'MBA',
        'MCA'
    ]
    
    # Job Categories
    JOB_CATEGORIES = [
        'Software Development',
        'Data Science',
        'Web Development',
        'Mobile Development',
        'Cloud Computing',
        'DevOps',
        'Networking',
        'Cybersecurity',
        'Database Administration',
        'Testing/QA',
        'Business Analysis',
        'Project Management',
        'Consulting',
        'Research & Development',
        'Others'
    ]
    
    # Skills Database
    SKILLS = [
        'Python', 'Java', 'JavaScript', 'C++', 'C#', 'PHP', 'Ruby', 'Go', 'Swift', 'Kotlin',
        'HTML', 'CSS', 'React', 'Angular', 'Vue.js', 'Node.js', 'Express.js', 'Django', 'Flask',
        'Spring Boot', 'ASP.NET', 'Laravel', 'Ruby on Rails',
        'SQL', 'MySQL', 'PostgreSQL', 'MongoDB', 'Oracle', 'SQLite', 'Redis',
        'AWS', 'Azure', 'GCP', 'Docker', 'Kubernetes', 'Jenkins', 'Git', 'GitHub', 'GitLab',
        'Machine Learning', 'Deep Learning', 'TensorFlow', 'PyTorch', 'Scikit-learn',
        'Data Analysis', 'Data Visualization', 'Tableau', 'Power BI', 'Excel',
        'Agile', 'Scrum', 'JIRA', 'Confluence', 'SDLC',
        'Communication', 'Teamwork', 'Leadership', 'Problem Solving', 'Time Management'
    ]
    
    @staticmethod
    def init_app(app):
        # Create necessary directories
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs('logs', exist_ok=True)
        os.makedirs('ml_model', exist_ok=True)
        os.makedirs('static/exports', exist_ok=True)


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_ECHO = False
    TEMPLATES_AUTO_RELOAD = True
    EXPLAIN_TEMPLATE_LOADING = False
    
    # Development email settings (use mailtrap or similar)
    MAIL_SERVER = 'smtp.mailtrap.io'
    MAIL_PORT = 2525
    MAIL_USERNAME = 'development_user'
    MAIL_PASSWORD = 'development_pass'


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False
    
    # Disable email in testing
    EMAIL_NOTIFICATIONS_ENABLED = False


class ProductionConfig(Config):
    DEBUG = False
    
    # Production database
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')
    
    # Production email
    MAIL_SERVER = os.environ.get('MAIL_SERVER')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    
    # Security settings for production
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Strict'
    
    # Use Redis for caching in production
    CACHE_TYPE = 'redis'
    CACHE_REDIS_URL = os.environ.get('REDIS_URL') or 'redis://localhost:6379/0'


config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}