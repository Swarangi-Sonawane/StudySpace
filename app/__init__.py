
import os
from py_compile import main

from dotenv import load_dotenv
from flask import Flask, app
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect

# Load environment variables from .env
load_dotenv()

# Initialize extensions
db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()

def create_app():
    # Create Flask application
    app = Flask(__name__)

    # Load configuration
    app.config.from_object("config.Config")

    # Connect extensions to Flask
    db.init_app(app)
    migrate.init_app(app, db)

    login_manager.init_app(app)
    login_manager.login_view = "main.login"

    from app import models
    from app.routes import main
    app.register_blueprint(main)

    app.config.from_object("config.Config")
    csrf.init_app(app)
    
    return app

@login_manager.user_loader
def load_user(user_id):
    from app.models import User
    return User.query.get(int(user_id))