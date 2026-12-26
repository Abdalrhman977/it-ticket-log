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
# "Waiting" = waiting on a purchase, an approval or a vendor (not on you).
STATUSES = ["Open", "In Progress", "Waiting", "Closed"]

# Bootstrap colour for each status badge (danger = red, warning = yellow,
# info = light blue, success = green). One place, used by every page.
STATUS_COLORS = {"Open": "danger", "In Progress": "warning",
                 "Waiting": "info", "Closed": "success"}

# What KIND of work a ticket is. Keeps the fault stats honest:
#   Fault   = something broke (power cut, router down, ERP error)
#   Request = someone asked for something (new user, file transfer, setup)
#   Routine = planned daily/weekly work (daily close, call center restart)
TICKET_TYPES = ["Fault", "Request", "Routine"]
TYPE_COLORS = {"Fault": "danger", "Request": "primary", "Routine": "secondary"}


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
    ticket_type = db.Column(db.String(20), nullable=False, default="Fault")   # see TICKET_TYPES

    # default=datetime.now -> filled automatically when the ticket is created
    # (pass the function, not datetime.now(), so it runs at save time)
    opened_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    closed_at = db.Column(db.DateTime)          # empty until the ticket is closed

    time_spent_minutes = db.Column(db.Integer)  # how long you worked on it
    reported_by = db.Column(db.String(100))     # who called: manager, cashier...

    # Added later (see NEW_COLUMNS in app.py). Time spent in "Waiting" is
    # subtracted from the time-to-resolve stats, so waiting a week for a new
    # part doesn't make your average look bad.
    waiting_minutes = db.Column(db.Integer)     # total minutes spent in Waiting so far
    waiting_since = db.Column(db.DateTime)      # when it went into Waiting (empty if not waiting)

    # Not a column: a shortcut to this ticket's notes (see the Note class below).
    # ticket.notes gives a list of Note objects, newest first.
    notes = db.relationship("Note", backref="ticket", order_by="Note.created_at.desc()",
                            cascade="all, delete-orphan")

    def __repr__(self):
        # How the object prints in the terminal - handy when debugging
        return f"<Ticket {self.id} {self.branch} {self.status}>"


class Note(db.Model):
    """
    One update on a ticket ("asked manager about fan", "fan approved").
    This is a SECOND table. Each note points to its ticket with ticket_id:
    that's a "foreign key", the classic one-to-many relationship
    (one ticket -> many notes).
    """
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("ticket.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    text = db.Column(db.Text, nullable=False)

    def __repr__(self):
        return f"<Note {self.id} on ticket {self.ticket_id}>"
