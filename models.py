"""
models.py - describes the database TABLE in Python.

SQLAlchemy is an "ORM": instead of writing SQL like
    INSERT INTO ticket (branch, problem) VALUES ('HQ', 'printer jam')
you create a Python object  Ticket(branch="HQ", problem="printer jam")
and SQLAlchemy writes the SQL for you.
"""
from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

# One shared database object. app.py connects it to the Flask app.
db = SQLAlchemy()

# The only allowed status values. Kept here so every file uses the same list.
STATUSES = ["Open", "In Progress", "Closed"]


class Ticket(db.Model):
    """One row in the 'ticket' table = one issue a branch called about."""

    # primary_key=True -> SQLite gives each new ticket the next number (1, 2, 3...)
    id = db.Column(db.Integer, primary_key=True)

    # nullable=False -> the database refuses a ticket without this value
    branch = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    device = db.Column(db.String(100))          # e.g. "POS 2", "NVR", "Cashier PC"
    problem = db.Column(db.Text, nullable=False)
    fix = db.Column(db.Text)                    # what you did to solve it
    root_cause = db.Column(db.Text)             # WHY it happened (useful for spotting patterns)
    status = db.Column(db.String(20), nullable=False, default="Open")

    # default=datetime.now -> filled automatically when the ticket is created
    # (pass the function, not datetime.now(), so it runs at save time)
    opened_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    closed_at = db.Column(db.DateTime)          # empty until the ticket is closed

    time_spent_minutes = db.Column(db.Integer)  # how long you worked on it
    reported_by = db.Column(db.String(100))     # who called: manager, cashier...

    def __repr__(self):
        # How the object prints in the terminal - handy when debugging
        return f"<Ticket {self.id} {self.branch} {self.status}>"
