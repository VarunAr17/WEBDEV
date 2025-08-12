from flask import render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import collections
import stripe

from app import db
from app.dashboard import dashboard
from app.models import Booking, Journey, Message, SavedCommute
from app.utils import paginate_list


@dashboard.route("/profile")
@login_required
def profile():
    """Set up of profile page."""
    user_bookings = Booking.query.filter_by(user_id=current_user.id).all()
    for booking in user_bookings:
        if booking.status == "active" and booking.journey.date_time < datetime.now():
            booking.status = "completed"
            db.session.commit()

    active_bookings = [
        b for b in user_bookings
        if b.status == "active"
        and not b.journey.is_temporarily_disabled
    ]
    past_bookings = [b for b in user_bookings if b.status in ["cancelled", "completed"]]

    active_one_time = [b for b in active_bookings if not b.journey.is_commute]
    active_commuting = [b for b in active_bookings if b.journey.is_commute]

    past_one_time = [b for b in past_bookings if not b.journey.is_commute]
    past_commuting = [b for b in past_bookings if b.journey.is_commute]

    saved_commutes = SavedCommute.query.filter_by(user_id=current_user.id, active=True).all()

    active_one_time_pagination = paginate_list(active_one_time, per_page=3, param_name="aot_page")
    active_commuting_pagination = paginate_list(active_commuting, per_page=3, param_name="ac_page")
    past_one_time_pagination = paginate_list(past_one_time, per_page=3, param_name="pot_page")
    past_commuting_pagination = paginate_list(past_commuting, per_page=3, param_name="pc_page")

    return render_template(
        "dashboard/dashboard_profile.html",
        user=current_user,
        active_one_time=active_one_time_pagination["items"],
        active_commuting=active_commuting_pagination["items"],
        past_one_time=past_one_time_pagination["items"],
        past_commuting=past_commuting_pagination["items"],
        saved_commutes=saved_commutes,
        active_one_time_pagination=active_one_time_pagination,
        active_commuting_pagination=active_commuting_pagination,
        past_one_time_pagination=past_one_time_pagination,
        past_commuting_pagination=past_commuting_pagination
    )



@dashboard.route("/topup", methods=["GET", "POST"])
@login_required
def topup():
    """Top-up user balance using stripe."""

    if request.method == "GET":
        return render_template("dashboard/topup.html")
    stripe.api_key = current_app.config["STRIPE_SECRET_KEY"]
    amount_str = request.form.get("amount", "0")
    try:
        amount = float(amount_str)
    except ValueError:
        flash("Invalid amount.")
        print("Invalid amount.")
        return redirect(url_for("dashboard.topup"))
    if amount <= 0:
        flash("Amount must be greater than 0.")
        print("Amount must be greater than 0.")
        return redirect(url_for("dashboard.topup"))

    checkout_session = stripe.checkout.Session.create(
        payment_method_types=["card"],
        line_items=[{
            "price_data": {
                "currency": "gbp",
                "product_data": {"name": f"Top-up £{amount:.2f}"},
                "unit_amount": int(amount * 100),
            },
            "quantity": 1,
        }],
        mode="payment",
        success_url=url_for("dashboard.topup_success", amount=amount, _external=True),
        cancel_url=url_for("dashboard.topup", _external=True),
    )

    return redirect(checkout_session.url, code=303)


@dashboard.route("/topup/success")
@login_required
def topup_success():
    """Adjust balances in database after top-up."""

    try:
        amount = float(request.args.get("amount", 0))
    except ValueError:
        amount = 0
    if amount > 0:
        current_user.balance += amount
        db.session.commit()
        flash(f"Top-up successful! £{amount:.2f} added.")
        print(f"Top-up successful! £{amount:.2f} added.")
    else:
        flash("No amount specified, but payment succeeded?")
        print("No amount specified, but payment succeeded?")

    return redirect(url_for("dashboard.profile"))


@dashboard.route("/journey_stats")
@login_required
def journey_stats():
    """Display user's journey statistics."""
    user_journeys = Journey.query.filter_by(user_id=current_user.id).all()
    completed_bookings = Booking.query.filter(
        Booking.journey_id.in_([j.id for j in user_journeys]),
        Booking.status == "completed"
    ).all()

    search_term = request.args.get("search", "").lower()
    if search_term:
        completed_bookings = [
            b for b in completed_bookings
            if (search_term in b.journey.start_location.lower()
                or search_term in b.journey.end_location.lower()
                or search_term in b.journey.date_time.strftime("%Y-%m-%d %H:%M").lower()
                or search_term in b.journey.title.lower())

        ]

    completed_bookings_pagination = paginate_list(completed_bookings, per_page=3, param_name="bookings_page")

    weekly_income = {}
    for booking in completed_bookings:
        week_start = booking.journey.date_time - timedelta(days=booking.journey.date_time.weekday())
        week_key = week_start.strftime("%Y-%m-%d")
        income = booking.booking_cost * 0.995

        if week_key in weekly_income:
            weekly_income[week_key] += income
        else:
            weekly_income[week_key] = income

    weekly_income = dict(sorted(weekly_income.items(), key=lambda x: x[0], reverse=True))
    weekly_income_items = list(weekly_income.items())
    weekly_income_pagination = paginate_list(weekly_income_items, per_page=3, param_name="weekly_page")

    return render_template(
        "dashboard/journey_stats.html",
        user_journeys=user_journeys,
        completed_bookings=completed_bookings_pagination["items"],
        completed_bookings_pagination=completed_bookings_pagination,
        weekly_income=weekly_income,
        weekly_income_paginated=weekly_income_pagination["items"],
        weekly_income_pagination=weekly_income_pagination,
        search_term=search_term
    )

