import re

from flask import render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from app import db
from app.cars import cars
from app.models import Car

@cars.route("/manage", methods=["GET"])
@login_required
def manage_cars():
    """View all cars owned by the user."""
    user_cars = Car.query.filter_by(user_id=current_user.id).all()
    return render_template("cars/manage_cars.html", cars=user_cars)

@cars.route("/add", methods=["GET", "POST"])
@login_required
def add_car():
    """Allow users to add a new car."""
    if request.method == "POST":
        full_name = request.form.get("full_name")
        car_type = request.form.get("car_type")
        license_plate = request.form.get("license_plate")
        car_brand = request.form.get("car_brand")
        car_model = request.form.get("car_model")

        if full_name == "" or car_type == "" or license_plate == "" or car_brand == "" or car_model == "":
            print("All fields required")
            flash("All fields required")
            return redirect(url_for("cars.add_car"))
        existing_car = Car.query.filter_by(license_plate=license_plate).first()
        if existing_car:
            print("A car with this license plate already exists!")
            flash("A car with this license plate already exists!")
            return redirect(url_for("cars.add_car"))
        uk_pattern = r"^[A-Z]{2}\d{2}\s?[A-Z]{3}$"
        if not(re.match(uk_pattern, license_plate)):
            print("License plate is not valid (for UK)!")
            flash("License plate is not valid (for UK)!")
            return redirect(url_for("cars.add_car"))

        new_car = Car(
            user_id=current_user.id,
            full_name=full_name,
            car_type=car_type,
            license_plate=license_plate,
            car_brand=car_brand,
            car_model=car_model
        )
        db.session.add(new_car)
        db.session.commit()

        print("Car added successfully!")
        return redirect(url_for("cars.manage_cars"))

    return render_template("cars/add_car.html")