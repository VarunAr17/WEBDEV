from flask import Blueprint

journeys = Blueprint("journeys", __name__)

from app.journeys import routes