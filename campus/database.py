# database.py
from flask_sqlalchemy import SQLAlchemy

# Single source of truth for db instance
db = SQLAlchemy()