from datetime import datetime, timedelta
from sqlalchemy import func
from app import db
from app.models import Booking

# calculate 0.5% fee income from last 7 days of bookings
def calculate_weekly_income():
    """Calculates total income (0.5% of journey costs) from bookings in the last 7 days."""
    one_week_ago = datetime.utcnow() - timedelta(days=7)

    weekly_income = (
        db.session.query(func.sum(Booking.booking_cost * 0.005))  # 0.5% fee
            .filter(Booking.booking_time >= one_week_ago)
            .scalar()
    )

    return weekly_income if weekly_income else 0

def calculate_4_week_income():
    """Returns a dictionary of the manager's income (0.5% of booking_cost) for each of the last 4 weeks."""
    now = datetime.utcnow()
    week_income = {}

    for i in range(4):
        start = now - timedelta(days=7*(i+1))
        end   = now - timedelta(days=7*i)
        label = f"Week {i+1} ({7*i}-{7*(i+1)}d ago)"
        income_value = (
            db.session.query(
                func.sum(Booking.booking_cost * 0.005)
            )
            .filter(Booking.booking_time >= start)
            .filter(Booking.booking_time < end)
            .scalar()
        )
        income_value = income_value if income_value else 0.0
        week_income[label] = income_value
    return week_income

