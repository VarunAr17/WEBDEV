from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash

from app import db
from app.management import management
from app.management.utils import calculate_4_week_income, calculate_weekly_income
from app.models import Booking, Journey, User
from app.utils import paginate_list


# manager login route
@management.route("/login", methods=["GET", "POST"])
def login():
    """Log in using existing manager details"""
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        user = User.query.filter_by(email=email, role="manager").first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            print("Logged in as Manager!")
            return redirect(url_for("management.dashboard"))
        elif email == "" or password == "":
            print("All fields required")
            flash("All fields required")
        else:
            print("Invalid credentials or not a manager!")
            flash("Invalid credentials or not a manager!")

    return render_template("management/management_login.html")

@management.route("/dashboard", methods=["GET", "POST"])
@login_required
def dashboard():
    """Display manager dashboard"""
    if current_user.role != "manager":
        print("Access denied!")
        return redirect(url_for("main.home"))
    weekly_income = calculate_weekly_income()

    # update booking fee percentage
    if request.method == "POST":
        new_fee = float(request.form.get("booking_fee")) / 100
        current_app.config['BOOKING_FEE'] = new_fee


    current_fee = current_app.config['BOOKING_FEE']

    return render_template("management/management_dashboard.html", weekly_income=weekly_income, 
                           current_fee=current_fee)

# view all registered users
@management.route("/users")
@login_required
def view_users():
    """View all registered users"""
    if current_user.role != "manager":
        print("Access denied!")
        return redirect(url_for("main.home"))

    search_term = request.args.get("search", "").lower()
    users = User.query.filter_by(role="user").all()

    if search_term:
        users = [
            u for u in users
            if (
                search_term in u.username.lower()
                or search_term in u.email.lower()
            )
        ]

    pagination = paginate_list(users, per_page=5, param_name="users_page")

    return render_template(
        "management/management_users.html",
        users=pagination["items"],
        pagination=pagination,
        search_term=search_term
    )

# delete a user by manager
@management.route("/delete_user/<int:user_id>")
@login_required
def delete_user(user_id):
    """Delete a user from the database"""
    if current_user.role != "manager":
        print("Access denied!")
        return redirect(url_for("main.home"))

    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    flash("User deleted successfully!", "success")
    return redirect(url_for("management.view_users"))


# view all journeys
@management.route("/journeys")
@login_required
def view_journeys():
    """View all created journeys"""
    if current_user.role != "manager":
        print("Access denied!")
        return redirect(url_for("main.home"))

    search_term = request.args.get("search", "").lower()
    journeys = Journey.query.order_by(Journey.date_time.asc()).all()

    if search_term:
        journeys = [
            j for j in journeys
            if (search_term in j.start_location.lower()
                or search_term in j.end_location.lower()
                or search_term in j.date_time.strftime("%Y-%m-%d %H:%M").lower()
                or search_term in j.title.lower())
                or (search_term in j.user.username.lower())
        ]

    pagination = paginate_list(journeys, per_page=3, param_name="journeys_page")

    return render_template(
        "management/management_journeys.html",
        journeys=pagination["items"],
        pagination=pagination,
        search_term=search_term
    )

# delete a journey by manager
@management.route("/delete_journey/<int:journey_id>")
@login_required
def delete_journey(journey_id):
    """Delete journey from the database"""
    if current_user.role != "manager":
        print("Access denied!")
        return redirect(url_for("main.home"))

    journey = Journey.query.get_or_404(journey_id)
    db.session.delete(journey)
    db.session.commit()
    flash("Journey deleted successfully!", "success")
    return redirect(url_for("management.view_journeys"))

@management.route("/income_stats")
@login_required
def income_stats():
    """Displays a bar chart for the manager's total income (0.5% fee) for each of the last 4 weeks."""
    if current_user.role != "manager":
        print("Access denied!")
        return redirect(url_for("main.home"))

    weekly_dict = calculate_4_week_income()
    return render_template(
        "management/management_stats.html",
        weekly_income=weekly_dict
    )
