from app import db
from flask_login import UserMixin
from datetime import datetime

# user model
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(10), default="user")  # 'user' or 'manager'
    balance = db.Column(db.Float, default=1000.00) # 1K FOR TESTING




# journey model
class Journey(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    start_location = db.Column(db.String(255), nullable=False)
    start_lat = db.Column(db.Float, nullable=True)
    start_lng = db.Column(db.Float, nullable=True)
    end_location = db.Column(db.String(255), nullable=False)
    end_lat = db.Column(db.Float, nullable=True)
    end_lng = db.Column(db.Float, nullable=True)
    date_time = db.Column(db.DateTime, nullable=False)
    cost = db.Column(db.Float, nullable=False)
    seats_available = db.Column(db.Integer, default=1)
    is_commute = db.Column(db.Boolean, default=False)
    boot_size = db.Column(db.String(50), nullable=True)
    accessibility = db.Column(db.Boolean, default=False)

    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    user = db.relationship("User", backref="journeys")

    car_id = db.Column(db.Integer, db.ForeignKey("car.id"), nullable=False)
    car = db.relationship("Car", backref="journeys")

    disabled_start = db.Column(db.DateTime, nullable=True)
    disabled_end = db.Column(db.DateTime, nullable=True)
    disabled_reason = db.Column(db.String(255), nullable=True)

    @property
    def is_editable(self):
        """A journey is editable if there's no active booking for it."""
        active_booking = Booking.query.filter_by(journey_id=self.id, status="active").first()
        return active_booking is None

    @property
    def is_temporarily_disabled(self):
        """Check if the current date is within the disabled range."""
        now = datetime.now()
        if self.disabled_start and self.disabled_end:
            return self.disabled_start <= now <= self.disabled_end
        return False

    @property
    def average_rating(self):
        """
        Computes the average rating across all bookings that have a non-null rating.
        Returns a float or None if no ratings yet.
        """
        rated_bookings = [b for b in self.bookings if b.rating is not None]
        if not rated_bookings:
            return None
        return sum(b.rating for b in rated_bookings) / len(rated_bookings)



# booking model
class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    journey_id = db.Column(db.Integer, db.ForeignKey('journey.id'), nullable=False)
    booking_time = db.Column(db.DateTime, default=db.func.current_timestamp())
    cancellation_time = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(20), default="active")  # "active", "completed", "cancelled"
    booking_cost = db.Column(db.Float, nullable=False)
    rating = db.Column(db.Integer, nullable=True)

    user = db.relationship("User", backref="bookings")
    journey = db.relationship("Journey", backref="bookings")





# car model
class Car(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    full_name = db.Column(db.String(200), nullable=False)
    car_type = db.Column(db.String(100), nullable=False)
    license_plate = db.Column(db.String(50), unique=True, nullable=False)
    car_brand = db.Column(db.String(100), nullable=False)
    car_model = db.Column(db.String(100), nullable=False)

    user = db.relationship("User", backref="cars")



class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    journey_id = db.Column(db.Integer, db.ForeignKey("journey.id"), nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    content = db.Column(db.Text, nullable=False)
    sender_role = db.Column(db.String(11), nullable=True)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())

    sender = db.relationship("User", backref="messages")
    journey = db.relationship("Journey", backref="messages")


class SavedCommute(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    journey_id = db.Column(db.Integer, db.ForeignKey("journey.id"), nullable=False)
    days = db.Column(db.String(50), nullable=True)
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())

    user = db.relationship("User", backref="saved_commutes")
    journey = db.relationship("Journey", backref="saved_by_users")

