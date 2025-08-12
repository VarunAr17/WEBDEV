from app import db
from app.models import User
from flask import redirect, url_for, flash
import re

def register_validation(username, email, password):
    """Return False if any one of the inputs isn't valid"""
    result = True

    # already existing field
    existing_email = User.query.filter_by(email=email).first()
    if existing_email:
        print("Email already registered!")
        flash("Email already registered!")
        result = False
    existing_username = User.query.filter_by(username=username).first()
    if existing_username:
        print("Username is already taken")
        flash("Username is already taken")
        result = False

    # invalid length
    if not (6 <= len(password) <= 15):
        print("Password must be between 6 and 15 characters")
        flash("Password must be between 6 and 15 characters")
        result = False
    if not (6 <= len(username) <= 15):
        print("Username must be between 6 and 15 characters")
        flash("Username must be between 6 and 15 characters")
        result = False

    # valid format for email
    if not re.match(r'^[^@]+@[^@]+\.[^@]+$', email):
        print("Invalid email")
        flash("Invalid email")
        result = False

    return result