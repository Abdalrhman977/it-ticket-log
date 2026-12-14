"""
app.py - the web app itself.

Each function with @app.route(...) is a "view": Flask calls it when the
browser opens that URL, and the function returns a page (or a file, or a redirect).

Run it with:   python app.py      then open http://127.0.0.1:5000
"""
import csv
import io
import os
from datetime import date, datetime, timedelta

import yaml
from flask import (Flask, Response, abort, flash, redirect, render_template,
                   request, url_for)
from sqlalchemy import or_

import backup
import reports
from models import STATUSES, Ticket, db

# ------------------------------------------------------------------ settings

# Folder this file lives in (D:\ticketing). We build every path from it,
# so the app works no matter which folder you start it from.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Environment variables let you point the app at ANOTHER database/config
# without changing code (used by the demo data and by tests):
#   $env:TICKETS_DB = "D:\ticketing\demo.db"
# If they are not set, the normal files are used.
# os.path.join(BASE_DIR, x): a short name like "demo.db" means "in the project
# folder"; a full path like "D:\other\x.db" is used as it is.
DB_PATH = os.path.join(BASE_DIR, os.environ.get("TICKETS_DB") or "tickets.db")

# Use config.yaml (your real names). If it doesn't exist - e.g. someone cloned
# the project from GitHub - fall back to config.example.yaml (fake names).
CONFIG_PATH = os.path.join(BASE_DIR, os.environ.get("TICKETS_CONFIG") or "config.yaml")
if not os.path.exists(CONFIG_PATH):
    CONFIG_PATH = os.path.join(BASE_DIR, "config.example.yaml")

# Port: 5000 normally. The always-on copy (serve.py) uses 5000, so while it runs,
# start a development copy on another port:  $env:TICKETS_PORT = "5001"
PORT = int(os.environ.get("TICKETS_PORT") or 5000)

# Backups go into a "backups" folder next to the database file.
BACKUP_DIR = os.path.join(os.path.dirname(os.path.abspath(DB_PATH)), "backups")

app = Flask(__name__)
# Absolute path on purpose: a relative one would land in an "instance" folder.
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + DB_PATH
# Needed for flash() messages (they are stored in a signed cookie).
# Fine for a localhost-only app; never reuse a fixed key on a real server.
app.config["SECRET_KEY"] = "local-only-dev-key"

db.init_app(app)

# Date formats used by the HTML inputs
FORM_DT = "%Y-%m-%dT%H:%M"   # <input type="datetime-local">
FORM_DATE = "%Y-%m-%d"       # <input type="date">


def load_config():
    """Read branches and categories from the YAML config file."""
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


CONFIG = load_config()  # read once at startup -> restart the app after editing it


def parse_dt(text, fmt=FORM_DT):
    """Turn '2026-12-13T14:30' from a form into a datetime. Empty/bad -> None."""
    try:
        return datetime.strptime(text, fmt) if text else None
    except ValueError:
        return None


# ------------------------------------------------------------------ helpers

def fill_ticket_from_form(ticket):
    """
    Copy the form fields into a Ticket object and check them.
    Returns a list of error messages (empty list = everything OK).
    Used by BOTH the new and the edit page, so the rules live in one place.
    """
    form = request.form
    errors = []

    # Never trust the dropdown alone: anyone can send any value to the server.
    if form.get("branch") not in CONFIG["branches"]:
        errors.append("Pick a valid branch.")
    if form.get("category") not in CONFIG["categories"]:
        errors.append("Pick a valid category.")
    if form.get("status") not in STATUSES:
        errors.append("Pick a valid status.")
    if not form.get("problem", "").strip():
        errors.append("Problem is required.")

    minutes = form.get("time_spent_minutes", "").strip()
    if minutes and not minutes.isdigit():
        errors.append("Time spent must be a whole number of minutes.")

    ticket.branch = form.get("branch")
    ticket.category = form.get("category")
    ticket.device = form.get("device", "").strip()
    ticket.problem = form.get("problem", "").strip()
    ticket.fix = form.get("fix", "").strip()
    ticket.root_cause = form.get("root_cause", "").strip()
    ticket.reported_by = form.get("reported_by", "").strip()
    ticket.time_spent_minutes = int(minutes) if minutes.isdigit() else None
    # opened_at is editable because you often log the call after it happened.
    # Left empty: keep the old time, or use "now" for a new ticket.
    ticket.opened_at = parse_dt(form.get("opened_at")) or ticket.opened_at or datetime.now()

    # --- closing logic ---
    # closed_at is editable too: if you log a ticket an hour after you fixed it,
    # "now" would be wrong and would spoil the average-time-to-resolve numbers.
    new_status = form.get("status")
    if new_status == "Closed":
        # typed time  ->  else the time it was already closed  ->  else now
        ticket.closed_at = parse_dt(form.get("closed_at")) or ticket.closed_at or datetime.now()
        if ticket.closed_at < ticket.opened_at:
            errors.append("Closed at can't be earlier than Opened at.")
    else:
        ticket.closed_at = None      # not closed (or re-opened) -> no close time
    ticket.status = new_status

    return errors


def filtered_query(args):
    """
    Stage 2: build ONE query from the filter values in the URL, e.g.
        /?branch=Branch-A&status=Open&q=printer
    Each filter that is filled in adds a WHERE condition.
    The list page AND the exports both use this, so they always match.
    """
    q = Ticket.query

    if args.get("branch"):
        q = q.filter(Ticket.branch == args["branch"])
    if args.get("category"):
        q = q.filter(Ticket.category == args["category"])
    if args.get("status"):
        q = q.filter(Ticket.status == args["status"])

    start = parse_dt(args.get("date_from"), FORM_DATE)
    if start:
        q = q.filter(Ticket.opened_at >= start)
    end = parse_dt(args.get("date_to"), FORM_DATE)
    if end:
        # "to 2026-12-13" means the WHOLE day, so: before the 14th at 00:00
        q = q.filter(Ticket.opened_at < end + timedelta(days=1))

    text = args.get("q", "").strip()
    if text:
        # LIKE '%printer%' = "contains printer". ilike = ignore upper/lower case.
        # SQLAlchemy sends the text as a parameter, so it's safe from SQL injection.
        like = f"%{text}%"
        q = q.filter(or_(Ticket.problem.ilike(like), Ticket.fix.ilike(like)))

    return q.order_by(Ticket.opened_at.desc())


# Columns used by both exports, in this order
EXPORT_FIELDS = ["id", "branch", "category", "device", "problem", "fix", "root_cause",
                 "status", "opened_at", "closed_at", "time_spent_minutes", "reported_by"]


def export_rows(tickets):
    """Turn tickets into plain lists (one per row) for CSV/Excel."""
    for t in tickets:
        row = []
        for field in EXPORT_FIELDS:
            value = getattr(t, field)   # getattr(t, "branch") is the same as t.branch
            if isinstance(value, datetime):
                value = value.strftime("%Y-%m-%d %H:%M")
            row.append(value)
        yield row


def export_filename(ext):
    return f"tickets-{date.today():%Y-%m-%d}.{ext}"


# ------------------------------------------------------------------ automatic backup

@app.before_request
def daily_backup():
    """
    Stage 4: runs before every page load. backup.make_daily_backup() only copies
    the database if TODAY's backup doesn't exist yet, so this is cheap.
    It means: the first time you use the app each day, a backup is made.
    """
    backup.make_daily_backup(DB_PATH, BACKUP_DIR, keep=30)


# ------------------------------------------------------------------ pages

@app.route("/")
def ticket_list():
    """Page 1: tickets, newest first, with filters and search (Stage 2)."""
    tickets = filtered_query(request.args).all()
    return render_template("list.html", tickets=tickets, config=CONFIG, statuses=STATUSES,
                           args=request.args, now=datetime.now())


@app.route("/new", methods=["GET", "POST"])
def ticket_new():
    """Page 2: GET shows an empty form, POST saves it."""
    ticket = Ticket(status="Open", opened_at=datetime.now())
    if request.method == "POST":
        errors = fill_ticket_from_form(ticket)
        if not errors:
            db.session.add(ticket)   # stage the new row...
            db.session.commit()      # ...and write it to tickets.db
            flash(f"Ticket #{ticket.id} saved.", "success")
            return redirect(url_for("ticket_list"))
        for e in errors:
            flash(e, "danger")
    return render_template("form.html", ticket=ticket, config=CONFIG,
                           statuses=STATUSES, form_dt=FORM_DT)


@app.route("/edit/<int:ticket_id>", methods=["GET", "POST"])
def ticket_edit(ticket_id):
    """Page 3: same form, filled with an existing ticket. Close it from here."""
    ticket = db.session.get(Ticket, ticket_id) or abort(404)
    if request.method == "POST":
        errors = fill_ticket_from_form(ticket)
        if not errors:
            db.session.commit()      # the object changed -> commit saves it
            flash(f"Ticket #{ticket.id} updated.", "success")
            return redirect(url_for("ticket_list"))
        db.session.rollback()        # throw away the bad changes
        for e in errors:
            flash(e, "danger")
    return render_template("form.html", ticket=ticket, config=CONFIG,
                           statuses=STATUSES, form_dt=FORM_DT)


@app.route("/dashboard")
def dashboard():
    """Stage 3: numbers and charts. The SQL lives in reports.py."""
    return render_template("dashboard.html", **reports.dashboard_data())


@app.route("/export.csv")
def export_csv():
    """Stage 4: download the CURRENT filtered list as CSV."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(EXPORT_FIELDS)                      # header row
    writer.writerows(export_rows(filtered_query(request.args)))
    # utf-8-sig adds a tiny marker so Excel shows Arabic/accented text correctly
    return Response(out.getvalue().encode("utf-8-sig"), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={export_filename('csv')}"})


@app.route("/export.xlsx")
def export_xlsx():
    """Stage 4: download the CURRENT filtered list as a real Excel file."""
    from openpyxl import Workbook   # imported here: only needed for this page

    wb = Workbook()
    ws = wb.active
    ws.title = "Tickets"
    ws.append(EXPORT_FIELDS)
    for row in export_rows(filtered_query(request.args)):
        ws.append(row)
    ws.freeze_panes = "A2"           # keep the header visible while scrolling

    out = io.BytesIO()
    wb.save(out)
    return Response(out.getvalue(),
                    mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename={export_filename('xlsx')}"})


# ------------------------------------------------------------------ database setup

def add_missing_columns(new_columns):
    """
    db.create_all() creates MISSING TABLES, but never changes a table that
    already exists. So when you add a field to models.py later, you also need
    to add the column to the existing database yourself, with SQL:
        ALTER TABLE ticket ADD COLUMN priority VARCHAR(20) DEFAULT 'Normal'
    This function does that for each column in new_columns that isn't there yet.
    (Big projects use a tool called Alembic / Flask-Migrate for this.)
    """
    with db.engine.begin() as conn:
        # PRAGMA table_info = SQLite's way to list a table's columns
        existing = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(ticket)")}
        for name, sql_type in new_columns.items():
            if name not in existing:
                conn.exec_driver_sql(f"ALTER TABLE ticket ADD COLUMN {name} {sql_type}")
                print(f"Added column '{name}' to the ticket table")


# Columns added AFTER the first version of the table. Example for your practice task:
#   NEW_COLUMNS = {"priority": "VARCHAR(20) DEFAULT 'Normal'"}
NEW_COLUMNS = {}

with app.app_context():
    db.create_all()                   # create the table the first time
    add_missing_columns(NEW_COLUMNS)  # upgrade an older table

if __name__ == "__main__":
    # 127.0.0.1 = only this PC can open it, not the rest of the network.
    # debug=True reloads the app when you save a file and shows errors in the browser.
    app.run(host="127.0.0.1", port=PORT, debug=True)
