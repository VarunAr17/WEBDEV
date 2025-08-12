import unittest
from app import create_app, db
from app.models import User
from werkzeug.security import generate_password_hash


class AuthTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['SECRET_KEY'] = 'test-secret-key'
        self.app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def test_1001_register_empty_email(self):
        response = self.client.post('/auth/register', data={
            'username': 'test1001',
            'email': '',
            'password': 'pass1001'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'All fields required', response.data)

    def test_1002_register_empty_password(self):
        response = self.client.post('/auth/register', data={
            'username': 'test1002',
            'email': 'test1002@gmail.com',
            'password': ''
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'All fields required', response.data)

    def test_1003_register_empty_username(self):
        response = self.client.post('/auth/register', data={
            'username': '',
            'email': 'test1003@gmail.com',
            'password': 'pass1003'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'All fields required', response.data)

    def test_1004_register_all_empty(self):
        response = self.client.post('/auth/register', data={
            'username': '',
            'email': '',
            'password': ''
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'All fields required', response.data)

    def test_1005_register_invalid_email(self):
        response = self.client.post('/auth/register', data={
            'username': 'test1005',
            'email': 'test1005@.com',
            'password': 'pass1005'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Invalid email', response.data)

    def test_1006_register_password_too_short(self):
        response = self.client.post('/auth/register', data={
            'username': 'test1006',
            'email': 'test1006@gmail.com',
            'password': 'pass6'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Password must be between 6 and 15 characters', response.data)

    def test_1007_register_username_too_short(self):
        response = self.client.post('/auth/register', data={
            'username': 'test7',
            'email': 'test1007@gmail.com',
            'password': 'pass1007'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Username must be between 6 and 15 characters', response.data)

    def test_1008_register_password_too_long(self):
        response = self.client.post('/auth/register', data={
            'username': 'test1008',
            'email': 'test1008@gmail.com',
            'password': 'password1008long'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Password must be between 6 and 15 characters', response.data)

    def test_1009_register_username_too_long(self):
        response = self.client.post('/auth/register', data={
            'username': 'test1009verylong',
            'email': 'test1009@gmail.com',
            'password': 'pass0009'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Username must be between 6 and 15 characters', response.data)

    def test_1010_register_all_fields_invalid(self):
        response = self.client.post('/auth/register', data={
            'username': 'test1010verylong',
            'email': 'test1010@.com',
            'password': 'pass0'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Username must be between 6 and 15 characters', response.data)
        self.assertIn(b'Invalid email', response.data)
        self.assertIn(b'Password must be between 6 and 15 characters', response.data)

    def test_1011_register_existing_email(self):
        existing_user = User(username='someUser', email='test@gmail.com', password='pass1011')
        db.session.add(existing_user)
        db.session.commit()
        response = self.client.post('/auth/register', data={
            'username': 'test1011',
            'email': 'test@gmail.com',
            'password': 'pass1011'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Email already registered', response.data)

    def test_1012_register_existing_username(self):
        existing_user = User(username='testUser', email='someone@gmail.com', password='pass1012')
        db.session.add(existing_user)
        db.session.commit()
        response = self.client.post('/auth/register', data={
            'username': 'testUser',
            'email': 'test1012@gmail.com',
            'password': 'pass1012'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Username is already taken', response.data)

    def test_1013_register_existing_email_and_username(self):
        existing_user = User(username='testUser', email='test@gmail.com', password='pass1013')
        db.session.add(existing_user)
        db.session.commit()
        response = self.client.post('/auth/register', data={
            'username': 'testUser',
            'email': 'test@gmail.com',
            'password': 'pass1013'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Email already registered', response.data)
        self.assertIn(b'Username is already taken', response.data)

    def test_1014_register_valid_fields(self):
        response = self.client.post('/auth/register', data={
            'username': 'test1014',
            'email': 'test1014@gmail.com',
            'password': 'pass1014'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Registration successful!', response.data)
        user = User.query.filter_by(email='test1014@gmail.com').first()
        self.assertIsNotNone(user)

    def test_2015_login_empty_email(self):
        response = self.client.post('/auth/login', data={
            'email': '',
            'password': 'pass2015'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'All fields required', response.data)

    def test_2016_login_empty_password(self):
        hashed_pw = generate_password_hash('somepass')
        user = User(username='test2016', email='test@gmail.com', password=hashed_pw)
        db.session.add(user)
        db.session.commit()
        response = self.client.post('/auth/login', data={
            'email': 'test@gmail.com',
            'password': ''
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'All fields required', response.data)

    def test_2017_login_both_empty(self):
        response = self.client.post('/auth/login', data={
            'email': '',
            'password': ''
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'All fields required', response.data)

    def test_2018_login_invalid_email(self):
        response = self.client.post('/auth/login', data={
            'email': 'test2018@gmail.com',
            'password': 'pass2018'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Invalid email or password', response.data)

    def test_2019_login_invalid_password(self):
        hashed_pw = generate_password_hash('correctpassword')
        user = User(username='testUser', email='test@gmail.com', password=hashed_pw)
        db.session.add(user)
        db.session.commit()
        response = self.client.post('/auth/login', data={
            'email': 'test@gmail.com',
            'password': 'pass2019'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Invalid email or password', response.data)

    def test_2020_login_valid_credentials(self):
        hashed_pw = generate_password_hash('passwordTest')
        user = User(username='someUser', email='test@gmail.com', password=hashed_pw)
        db.session.add(user)
        db.session.commit()
        response = self.client.post('/auth/login', data={
            'email': 'test@gmail.com',
            'password': 'passwordTest'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Welcome', response.data)


if __name__ == '__main__':
    unittest.main()

