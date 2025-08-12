from app import create_app, db
from app.models import User
from werkzeug.security import generate_password_hash

app = create_app()
with app.app_context():
    User.query.filter(
        (User.username == 'admin') | (User.email == 'admin@gmail.com')
    ).delete()
    db.session.commit()

    admin = User(username='admin', email='admin@gmail.com', password=generate_password_hash('admin', method='pbkdf2:sha256'), role='manager', balance=1000.00)
    db.session.add(admin)
    db.session.commit()

    print("Admin user created (previous deleted).")

