from datetime import datetime, timedelta
import re

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_mail import Message as MailMessage
from flask_socketio import SocketIO, emit, join_room, leave_room
from sqlalchemy import and_

from app import db, mail, socketio
from app.journeys import journeys
from app.models import Booking, Car, Journey, Message, SavedCommute, User
from app.utils import paginate_list



# show available commuting and one-time journeys
@journeys.route("/view", methods=["GET", "POST"])
@login_required
def view_journeys():
    """Display commuting vs. one-time journeys separately, with search functionality."""
    search_term = request.args.get("search", "").lower()

    commuting_journeys = Journey.query.filter(
        Journey.is_commute == True,
        Journey.seats_available > 0,
    ).all()
    commuting_journeys = [
        j for j in commuting_journeys
        if not j.is_temporarily_disabled and (
            search_term in j.start_location.lower()
            or search_term in j.end_location.lower()
            or search_term in j.date_time.strftime("%Y-%m-%d %H:%M").lower()
            or search_term in j.user.username.lower()
        )
    ] if search_term else [
        j for j in commuting_journeys if not j.is_temporarily_disabled
    ]

    onetime_journeys = Journey.query.filter(
        Journey.is_commute == False,
        Journey.seats_available > 0
    ).all()
    onetime_journeys = [
        j for j in onetime_journeys
        if not j.is_temporarily_disabled and (
            search_term in j.start_location.lower()
            or search_term in j.end_location.lower()
            or search_term in j.date_time.strftime("%Y-%m-%d %H:%M").lower()
            or search_term in j.user.username.lower()
        )
    ] if search_term else [
        j for j in onetime_journeys if not j.is_temporarily_disabled
    ]

    commuting_pagination = paginate_list(commuting_journeys, per_page=3, param_name="commuting_page")
    onetime_pagination = paginate_list(onetime_journeys, per_page=3, param_name="onetime_page")

    hidden_commuting_journeys = Journey.query.filter(
        Journey.is_commute == True,
        Journey.seats_available == 0
    ).all()
    hidden_onetime_journeys = Journey.query.filter(
        Journey.is_commute == False,
        Journey.seats_available == 0
    ).all()

    return render_template(
        "journeys/journeys_view.html",
        commuting_journeys=commuting_pagination["items"],
        onetime_journeys=onetime_pagination["items"],
        hidden_commuting_journeys=hidden_commuting_journeys,
        hidden_onetime_journeys=hidden_onetime_journeys,
        commuting_pagination=commuting_pagination,
        onetime_pagination=onetime_pagination,
        search_term=search_term
    )



# create and submit a new journey
@journeys.route("/submit", methods=["GET", "POST"])
@login_required
def submit_journey():
    """Insert a new journey into the database."""
    if request.method == "POST":
        # Form fields including coordinates
        title = request.form.get("title")
        start_loc = request.form.get("start_location")
        end_loc = request.form.get("end_location")
        start_lat = request.form.get("start_lat")
        start_lng = request.form.get("start_lng")
        end_lat = request.form.get("end_lat")
        end_lng = request.form.get("end_lng")
        date_time_str = request.form.get("date_time")
        cost = request.form.get("cost")
        seats = request.form.get("seats")
        commute_type = request.form.get("commute_type")
        boot_size = request.form.get("boot_size")
        accessibility_val = request.form.get("accessibility")
        car_id = request.form.get("car_id")

        # Process basic values
        dt_obj = datetime.strptime(date_time_str, "%Y-%m-%dT%H:%M")
        is_commute = (commute_type == "commute")
        is_accessible = (accessibility_val == "true")

        # Check user owns selected car
        car = Car.query.filter_by(id=car_id, user_id=current_user.id).first()
        if not car:
            flash("Invalid car selection!")
            return redirect(url_for("journeys.submit_journey"))

        # Save journey with coordinates
        new_journey = Journey(
            title=title,
            start_location=start_loc,
            start_lat=start_lat,
            start_lng=start_lng,
            end_location=end_loc,
            end_lat=end_lat,
            end_lng=end_lng,
            date_time=dt_obj,
            cost=float(cost),
            seats_available=int(seats),
            is_commute=is_commute,
            boot_size=boot_size,
            accessibility=is_accessible,
            user_id=current_user.id,
            car_id=car_id
        )

        db.session.add(new_journey)
        db.session.commit()

        print("Journey submitted successfully!")
        return redirect(url_for("journeys.view_journeys"))

    # load user's cars for dropdown
    user_cars = Car.query.filter_by(user_id=current_user.id).all()
    return render_template("journeys/journeys_submit.html", cars=user_cars)


# book a journey and process payment

@journeys.route("/book/<int:journey_id>", methods=["GET", "POST"])
@login_required
def book_journey(journey_id):
    journey = Journey.query.get_or_404(journey_id)
    if journey.seats_available < 1:
        print("No seats left for this journey.")
        flash("No seats left for this journey.")
        return redirect(url_for("journeys.view_journeys"))
    base_cost = journey.cost

    if journey.is_commute:
        week_start = journey.date_time - timedelta(days=journey.date_time.weekday())
        week_end = week_start + timedelta(days=7)

        existing_commutes_this_week = Booking.query.filter(
            Booking.user_id == current_user.id,
            Booking.status.in_(["active", "completed"]),
            Booking.journey.has(
                and_(
                    Journey.is_commute == True,
                    Journey.date_time >= week_start,
                    Journey.date_time < week_end
                )
            )
        ).count()

        if existing_commutes_this_week >= 4:
            base_cost *= 0.90  # 10% discount
            flash("Frequent commuter discount applied (10% off)!")
            print("Frequent commuter discount applied (10% off)!")

    booking_cost = base_cost

    management_fee = base_cost * current_app.config.get('BOOKING_FEE', 0.005)

    if request.method == "POST":
        if current_user.balance < journey.cost:
            print("Insufficient balance! Please top up your account.")
            flash("Insufficient balance! Please top up your account.")
            return redirect(url_for("journeys.view_journeys"))

        current_user.balance -= booking_cost

        manager = User.query.filter_by(role="manager").first()
        if manager:
            manager.balance += management_fee

        journey.user.balance += (booking_cost - management_fee)
        journey.seats_available -= 1

        new_booking = Booking(
            user_id=current_user.id,
            journey_id=journey.id,
            status="active",
            booking_cost=booking_cost
        )
        db.session.add(new_booking)
        db.session.commit()

        # Send email confirmation to the user
        subject = "Booking Confirmation"
        body = (
            f"Dear {current_user.username},\n\n"
            f"Your booking for {journey.title} has been confirmed.\n"
            f"See the website for more details."
        )
        msg = MailMessage(subject=subject, recipients=[current_user.email])
        msg.body = body

        try:
            mail.send(msg)
        except Exception as e:
            flash(f"Booking confirmed, but email failed to send: {e}", "warning")

        print(f"Booking successful! £{booking_cost:.2f} deducted from your account.")
        return redirect(url_for("journeys.booking_confirm", booking_id=new_booking.id))

    return render_template("journeys/journey_confirm.html", journey=journey, booking_cost=journey.cost)



@journeys.route("/confirm/<int:booking_id>")
@login_required
def booking_confirm(booking_id):
    """Display confirmation details for the newly booked journey."""
    booking = Booking.query.get_or_404(booking_id)
    if booking.user_id != current_user.id:
        print("Access denied!")
        return redirect(url_for("journeys.view_journeys"))

    return render_template("journeys/booking_confirm.html", booking=booking, booking_cost=booking.booking_cost)


@journeys.route("/manage", methods=["GET"])
@login_required
def manage_journeys():
    """Show journeys created by the user that are editable."""
    user_journeys = Journey.query.filter_by(user_id=current_user.id).all()

    one_time = [j for j in user_journeys if not j.is_commute]
    commuting = [j for j in user_journeys if j.is_commute]

    one_time_pagination = paginate_list(one_time, per_page=3, param_name="onetime_page")
    commuting_pagination = paginate_list(commuting, per_page=3, param_name="commuting_page")

    return render_template(
        "journeys/manage_journeys.html",
        onetime_journeys=one_time_pagination["items"],
        commuting_journeys=commuting_pagination["items"],
        one_time_pagination=one_time_pagination,
        commuting_pagination=commuting_pagination
    )



@journeys.route("/edit/<int:journey_id>", methods=["GET", "POST"])
@login_required
def edit_journey(journey_id):
    """Allow user to edit their journey if it's not actively booked."""
    journey = Journey.query.get_or_404(journey_id)

    if journey.user_id != current_user.id:
        print("Unauthorized access!")
        return redirect(url_for("journeys.manage_journeys"))

    if not journey.is_editable:
        print("This journey has an active booking and cannot be edited.")
        return redirect(url_for("journeys.manage_journeys"))

    if request.method == "POST":
        new_cost = float(request.form.get("cost"))
        lower_price = request.form.get("lower_price")
        new_start = request.form.get("start_location")
        new_end = request.form.get("end_location")
        new_time_str = request.form.get("date_time")
        new_seats = int(request.form.get("seats"))
        new_boot_size = request.form.get("boot_size")
        new_accessibility = (request.form.get("accessibility") == "true")

        if lower_price:
            discount_percentage = float(request.form.get("discount_percentage", 0))
            new_cost *= (1 - discount_percentage / 100)

        journey.cost = new_cost
        journey.start_location = new_start
        journey.end_location = new_end
        journey.date_time = datetime.strptime(new_time_str, "%Y-%m-%dT%H:%M")
        journey.seats_available = new_seats
        journey.boot_size = new_boot_size
        journey.accessibility = new_accessibility

        db.session.commit()
        print("Journey updated successfully!")
        return redirect(url_for("journeys.manage_journeys"))

    return render_template("journeys/edit_journey.html", journey=journey)


@journeys.route("/cancel/<int:booking_id>", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    """Allow users to cancel a booking and get a refund based on time left."""
    booking = Booking.query.get_or_404(booking_id)

    if booking.user_id != current_user.id:
        print("Unauthorized action!")
        return redirect(url_for("dashboard.profile"))

    if booking.status == "cancelled":
        print("This booking has already been cancelled.")
        return redirect(url_for("dashboard.profile"))

    journey = booking.journey
    journey_owner = journey.user
    time_left = (journey.date_time - datetime.now()).total_seconds() / 60

    if time_left > 15:
        refund_amount = booking.booking_cost
        print(f"Booking cancelled successfully! £{refund_amount:.2f} refunded.")
        flash(f"Booking cancelled successfully! £{refund_amount:.2f} refunded.")
        current_user.balance += refund_amount
        journey_owner.balance -= refund_amount
    else:
        refund_amount = booking.booking_cost * 0.25
        penalty_amount = booking.booking_cost * 0.75
        print(f"Booking cancelled late. £{refund_amount:.2f} refunded, £{penalty_amount:.2f} kept by journey owner.")
        flash(f"Booking cancelled late. £{refund_amount:.2f} refunded, £{penalty_amount:.2f} kept by journey owner.")
        current_user.balance += refund_amount
        journey_owner.balance -= refund_amount

    booking.status = "cancelled"
    booking.cancellation_time = datetime.now()

    journey.seats_available += 1
    db.session.commit()

    return redirect(url_for("dashboard.profile"))


@journeys.route("/chat/<int:journey_id>")
@login_required
def chat(journey_id):
    """Allow users to enter a chat room for a journey."""
    journey = Journey.query.get_or_404(journey_id)

    if not (current_user.id == journey.user_id or
            Booking.query.filter_by(user_id=current_user.id, journey_id=journey.id).first()):
        print("You are not a participant in this journey.")
        flash("You are not a participant in this journey.")
        return redirect(url_for("dashboard.profile"))

    messages = Message.query.filter_by(journey_id=journey_id).order_by(Message.timestamp).all()
    return render_template("journeys/chat.html", journey=journey, messages=messages)


@socketio.on("join_room")
def handle_join(data):
    journey_id = data["journey_id"]
    join_room(journey_id)
    emit("message", {"msg": f"{current_user.username} has joined the chat!"}, room=journey_id)


@socketio.on("send_message")
def handle_send_message(data):
    journey_id = data["journey_id"]
    content = data["message"]
    if not content.strip():
        return

    journey = Journey.query.filter(Journey.id == journey_id).first()
    sender_role = "(Passenger)"
    if current_user.id == journey.user_id:
        sender_role = "(Driver)"

    new_message = Message(
        journey_id=journey_id,
        sender_id=current_user.id,
        content=content,
        sender_role=sender_role
    )
    db.session.add(new_message)
    db.session.commit()

    emit("message", {
        "username": current_user.username,
        "content": content,
        "role": sender_role
    }, room=journey_id)



@journeys.route("/save_commute/<int:booking_id>", methods=["POST"])
@login_required
def save_commute(booking_id):
    """Save the commute for easy re-booking if it's a commuter journey."""
    booking = Booking.query.get_or_404(booking_id)

    if booking.user_id != current_user.id:
        print("Unauthorized action!")
        flash("Unauthorized action!")
        return redirect(url_for("dashboard.profile"))

    if not booking.journey.is_commute:
        print("This journey is not marked as a commuter journey.")
        flash("This journey is not marked as a commuter journey.")
        return redirect(url_for("dashboard.profile"))

    save_commute_flag = request.form.get("save_commute")
    commute_days = request.form.get("commute_days", "").strip()

    if save_commute_flag == "true":
        new_saved = SavedCommute(
            user_id=current_user.id,
            journey_id=booking.journey_id,
            days=commute_days,
            active=True
        )
        db.session.add(new_saved)
        db.session.commit()
        print("Your commuter journey was saved for easy re-booking!")
        flash("Your commuter journey was saved for easy re-booking!")
    else:
        print("Commute not saved.")
        flash("Commute not saved.")

    return redirect(url_for("dashboard.profile"))


@journeys.route("/rebook_commute/<int:saved_id>", methods=["POST"])
@login_required
def rebook_commute(saved_id):
    """Create a new booking from a saved commute (if seats exist)."""
    sc = SavedCommute.query.get_or_404(saved_id)

    if sc.user_id != current_user.id:
        print("Unauthorised action!")
        flash("Unauthorized action!")
        return redirect(url_for("dashboard.profile"))

    journey = sc.journey
    if journey.seats_available < 1:
        print("No seats left for this journey (can't rebook).")
        flash("No seats left for this journey (can't rebook).")
        return redirect(url_for("dashboard.profile"))

    base_cost = journey.cost
    booking_cost = base_cost * 0.995

    if current_user.balance < booking_cost:
        print("Insufficient balance for rebooking. Please top up your account.")
        flash("Insufficient balance for rebooking. Please top up your account.")
        return redirect(url_for("dashboard.profile"))

    current_user.balance -= booking_cost
    journey.user.balance += booking_cost
    journey.seats_available -= 1

    new_booking = Booking(
        user_id=current_user.id,
        journey_id=journey.id,
        status="active",
        booking_cost=booking_cost
    )
    db.session.add(new_booking)
    db.session.commit()

    print("Successfully rebooked your commuter journey!")
    return redirect(url_for("journeys.booking_confirm", booking_id=new_booking.id))


@journeys.route("/disable_commute/<int:saved_id>", methods=["POST"])
@login_required
def disable_commute(saved_id):
    """Disable an active saved commute so it won't appear in the dashboard."""
    sc = SavedCommute.query.get_or_404(saved_id)

    if sc.user_id != current_user.id:
        print("Unauthorized action!")
        flash("Unauthorized action!")
        return redirect(url_for("dashboard.profile"))

    sc.active = False
    db.session.commit()
    print("Saved commute disabled.")
    return redirect(url_for("dashboard.profile"))

@journeys.route("/disable_form/<int:journey_id>", methods=["GET"])
@login_required
def disable_form(journey_id):
    """Show a form to set the temporary disable start/end for a commuter journey."""
    journey = Journey.query.get_or_404(journey_id)

    if journey.user_id != current_user.id:
        print("Unauthorized.")
        return redirect(url_for("journeys.manage_journeys"))

    if not journey.is_commute:
        print("This journey is not commuter-based. Can't disable in that sense.")
        return redirect(url_for("journeys.manage_journeys"))

    return render_template("journeys/disable_journey.html", journey=journey)


@journeys.route("/disable_journey/<int:journey_id>", methods=["GET","POST"])
@login_required
def disable_journey(journey_id):
    """Temporarily disable the commuter journey between given start/end times."""
    journey = Journey.query.get_or_404(journey_id)

    if journey.user_id != current_user.id:
        print("Unauthorized.")
        return redirect(url_for("journeys.manage_journeys"))

    start_str = request.form.get("start")
    end_str = request.form.get("end")
    reason = request.form.get("reason", "No reason provided").strip()

    try:
        disabled_start = datetime.strptime(start_str, "%Y-%m-%d %H:%M")
        disabled_end = datetime.strptime(end_str, "%Y-%m-%d %H:%M")
    except ValueError:
        print("Invalid date format. Use YYYY-MM-DD HH:MM")
        flash("Invalid date format. Use YYYY-MM-DD HH:MM")
        return redirect(url_for("journeys.disable_form", journey_id=journey.id))

    if disabled_start >= disabled_end:
        print("Disable Start must be before Disable End.")
        flash("Disable Start must be before Disable End.")
        return redirect(url_for("journeys.disable_form", journey_id=journey.id))

    journey.disabled_start = disabled_start
    journey.disabled_end = disabled_end
    journey.disabled_reason = reason
    db.session.commit()


    notify_users_of_disable(journey)

    print("Journey temporarily disabled. Other users will be notified.")
    return redirect(url_for("journeys.manage_journeys"))


def notify_users_of_disable(journey):
    msg_text = (
        f"The journey '{journey.title}' is temporarily disabled from "
        f"{journey.disabled_start} to {journey.disabled_end} due to: {journey.disabled_reason}"
    )

    system_message = Message(
        journey_id=journey.id,
        sender_id=journey.user_id,
        content=msg_text
    )
    db.session.add(system_message)
    db.session.commit()

    socketio.emit("message", {
        "username": "System",
        "content": msg_text
    }, room=journey.id)



@journeys.route("/enable_journey/<int:journey_id>", methods=["POST"])
@login_required
def enable_journey(journey_id):
    """Re-enable a previously disabled journey by clearing out the disabled fields."""
    journey = Journey.query.get_or_404(journey_id)

    if journey.user_id != current_user.id:
        print("Unauthorized action!")
        return redirect(url_for("journeys.manage_journeys"))

    journey.disabled_start = None
    journey.disabled_end = None
    journey.disabled_reason = None

    db.session.commit()

    print(f"Journey '{journey.title}' is now re-enabled!")
    return redirect(url_for("journeys.manage_journeys"))

@journeys.route("/rate_journey/<int:booking_id>", methods=["GET", "POST"])
@login_required
def rate_journey(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    if booking.user_id != current_user.id:
        print("Unauthorized action!")
        flash("Unauthorized action!")
        return redirect(url_for("dashboard.profile"))

    if booking.status != "completed":
        print("You can only rate a completed journey.")
        flash("You can only rate a completed journey.")
        return redirect(url_for("dashboard.profile"))

    if request.method == "POST":
        rating_str = request.form.get("rating")
        try:
            rating_val = int(rating_str)
            if rating_val < 1 or rating_val > 5:
                raise ValueError("Out of range")
        except:
            flash("Invalid rating value.", "danger")
            return redirect(url_for("journeys.rate_journey", booking_id=booking.id))

        booking.rating = rating_val
        db.session.commit()
        print("Thanks for rating this journey!")
        flash("Thanks for rating this journey!")
        return redirect(url_for("dashboard.profile"))

    return render_template("journeys/rate_journey.html", booking=booking)

