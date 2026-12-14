"""
reports.py - Stage 3: the numbers behind the dashboard.

Every function here is one SQL query. The comment above each one shows the
plain SQL that SQLAlchemy sends, so you can compare the two styles.
Tip: you can run the same SQL yourself in "DB Browser for SQLite".
"""
from datetime import datetime, timedelta

from sqlalchemy import func

from models import Ticket, db


def count_by(column):
    """
    Tickets per branch (or per category):
        SELECT branch, COUNT(id) FROM ticket GROUP BY branch ORDER BY COUNT(id) DESC
    GROUP BY = put rows with the same branch in one bucket; COUNT = size of each bucket.
    """
    total = func.count(Ticket.id)
    return db.session.query(column, total).group_by(column).order_by(total.desc()).all()


def count_by_month():
    """
    Tickets per month:
        SELECT strftime('%Y-%m', opened_at) AS month, COUNT(id)
        FROM ticket GROUP BY month ORDER BY month
    strftime turns '2026-12-13 14:30' into '2026-12', so all December rows group together.
    """
    month = func.strftime("%Y-%m", Ticket.opened_at)
    return db.session.query(month, func.count(Ticket.id)).group_by(month).order_by(month).all()


def avg_hours_to_resolve():
    """
    Average time from opened to closed, in hours (closed tickets only):
        SELECT AVG((julianday(closed_at) - julianday(opened_at)) * 24)
        FROM ticket WHERE closed_at IS NOT NULL
    julianday() turns a date into a number of days, so subtracting gives days;
    * 24 turns days into hours.
    """
    days = func.julianday(Ticket.closed_at) - func.julianday(Ticket.opened_at)
    result = db.session.query(func.avg(days * 24)).filter(Ticket.closed_at.isnot(None)).scalar()
    return round(result, 1) if result is not None else None


def top_repeat_problems(limit=5):
    """
    Same branch + same category, reported more than once:
        SELECT branch, category, COUNT(id) AS n FROM ticket
        GROUP BY branch, category HAVING n > 1 ORDER BY n DESC LIMIT 5
    HAVING is like WHERE, but it filters the GROUPS (after counting).
    """
    n = func.count(Ticket.id)
    return (db.session.query(Ticket.branch, Ticket.category, n)
            .group_by(Ticket.branch, Ticket.category)
            .having(n > 1)
            .order_by(n.desc())
            .limit(limit)
            .all())


def old_open_tickets(days=2):
    """
    Not closed yet (Open OR In Progress) and opened more than 2 days ago:
        SELECT * FROM ticket WHERE status != 'Closed' AND opened_at < :cutoff
        ORDER BY opened_at
    """
    cutoff = datetime.now() - timedelta(days=days)
    return (Ticket.query
            .filter(Ticket.status != "Closed", Ticket.opened_at < cutoff)
            .order_by(Ticket.opened_at)
            .all())


def dashboard_data():
    """Collect everything the dashboard page needs into one dict."""
    by_branch = count_by(Ticket.branch)
    by_category = count_by(Ticket.category)
    by_month = count_by_month()
    return {
        "total": Ticket.query.count(),
        "open_count": Ticket.query.filter(Ticket.status != "Closed").count(),
        "avg_hours": avg_hours_to_resolve(),
        # Charts need two separate lists: labels and numbers
        "branch_labels": [row[0] for row in by_branch],
        "branch_counts": [row[1] for row in by_branch],
        "category_labels": [row[0] for row in by_category],
        "category_counts": [row[1] for row in by_category],
        "month_labels": [row[0] for row in by_month],
        "month_counts": [row[1] for row in by_month],
        "repeats": top_repeat_problems(),
        "old_open": old_open_tickets(),
        "now": datetime.now(),
    }
