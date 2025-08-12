from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_mail import Mail
from flask_socketio import SocketIO
import os

db = SQLAlchemy()
socketio = SocketIO()
migrate = Migrate()

mail = Mail()

def create_app():
    app = Flask(__name__)

    # Config loaded from parent directory, (config one level above)
    app.config.from_pyfile('../config.py')

    # Initialise the database
    db.init_app(app)
    socketio.init_app(app)
    migrate.init_app(app, db)

    # Initialise Flask-Mail
    mail.init_app(app)

    # Initialise Flask Login
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = "auth.login" # If not authorised go to login page

    # Prevents circular import as for example init file will run first
    # to import User from models.py and then this models will try import
    # db from this init file however db hasn't been created yet, that's
    # why it is here and not at the top

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Blueprints
    from app.auth.routes import auth
    app.register_blueprint(auth, url_prefix="/auth") # Authentication module

    from app.journeys.routes import journeys
    app.register_blueprint(journeys, url_prefix="/journeys")  # Journey booking module

    from app.dashboard.routes import dashboard
    app.register_blueprint(dashboard, url_prefix="/dashboard")  # User dashboard module

    from app.management import management
    app.register_blueprint(management, url_prefix="/management") # management module

    from app.cars import cars
    app.register_blueprint(cars, url_prefix="/cars")

    from app.views import main
    app.register_blueprint(main)

    return app

