from flask import render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash

from app.auth import auth
from app import db
from app.models import User
from app.auth.utils import register_validation

@auth.route("/register", methods=["GET", "POST"])
def register():
    """Register a new user into the database, with hashed password"""
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")

        # validation
        if username == "" or email == "" or password == "":
            print("All fields required")
            flash("All fields required")   
            return redirect(url_for("auth.register"))
        if not(register_validation(username, email, password)):
            return redirect(url_for("auth.register"))

        hashed_pw = generate_password_hash(password, method="pbkdf2:sha256")
        new_user = User(username=username, email=email, password=hashed_pw)
        db.session.add(new_user)
        db.session.commit()

        print("Registration successful! You can now log in.")
        flash("Registration successful! You can now log in.")
        return redirect(url_for("auth.login"))
    return render_template("auth/register.html")

@auth.route("/login", methods=["GET", "POST"])
def login():
    """User logs in on an existing account"""
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        # validation
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            print("Logged in successfully!")
            return redirect(url_for("dashboard.profile"))
        elif email == "" or password == "":
            print("All fields required")
            flash("All fields required")
        else:
            print("Invalid email or password")
            flash("Invalid email or password")

    return render_template("auth/login.html")

@auth.route("/logout")
@login_required
def logout():
    """Current user is logged out"""
    logout_user()
    print("You have been logged out.")
    flash("You have been logged out.")
    return redirect(url_for("auth.login"))