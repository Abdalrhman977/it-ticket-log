"""
reports.py - Stage 3: the numbers behind the dashboard.

Every function here is one SQL query. The comment above each one shows the
plain SQL that SQLAlchemy sends, so you can compare the two styles.
Tip: you can run the same SQL yourself in "DB Browser for SQLite".
"""
from datetime import date, datetime, timedelta

from sqlalchemy import func

from models import Ticket, db


def count_by(column, *conditions, limit=None):
    """
    Tickets per branch (or per category):
        SELECT branch, COUNT(id) FROM ticket
        [WHERE ...conditions...]
        GROUP BY branch ORDER BY COUNT(id) DESC, branch [LIMIT n]
    GROUP BY = put rows with the same branch in one bucket; COUNT = size of each bucket.
    *conditions = any number of extra WHERE conditions (optional), e.g.
        count_by(Ticket.branch, Ticket.category == "Power")
    """
    total = func.count(Ticket.id)
    q = db.session.query(column, total).filter(*conditions)
    # Ties (same count) are sorted by name, so the order never jumps around
    q = q.group_by(column).order_by(total.desc(), column)
    if limit:
        q = q.limit(limit)
    return q.all()


def tickets_per_day(days=7):
    """
    Tickets per day for the last 7 days (today included):
        SELECT date(opened_at) AS day, COUNT(id) FROM ticket
        WHERE opened_at >= :start GROUP BY day
    Days with no tickets don't come back from SQL at all, so Python fills in
    the zeros - otherwise the chart would skip those days.
    """
    start = date.today() - timedelta(days=days - 1)
    day = func.date(Ticket.opened_at)          # '2026-12-14 09:30' -> '2026-12-14'
    rows = (db.session.query(day, func.count(Ticket.id))
            .filter(Ticket.opened_at >= datetime.combine(start, datetime.min.time()))
            .group_by(day).all())
    counts_by_day = dict(rows)                 # {'2026-12-14': 3, ...}

    labels, counts = [], []
    for i in range(days):
        d = start + timedelta(days=i)
        labels.append(d.strftime("%a %d"))     # e.g. 'Mon 14'
        counts.append(counts_by_day.get(d.isoformat(), 0))   # 0 if the day is missing
    return labels, counts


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
    Average time from opened to closed, in hours (closed tickets only),
    NOT counting the time a ticket spent in "Waiting":
        SELECT AVG((julianday(closed_at) - julianday(opened_at)) * 24
                   - COALESCE(waiting_minutes, 0) / 60.0)
        FROM ticket WHERE closed_at IS NOT NULL
    julianday() turns a date into a number of days, so subtracting gives days;
    * 24 turns days into hours.
    COALESCE(x, 0) = "x, or 0 if x is empty" (old tickets have no waiting_minutes).
    / 60.0 (not / 60): with two whole numbers SQLite would drop the decimals.
    """
    days = func.julianday(Ticket.closed_at) - func.julianday(Ticket.opened_at)
    waiting_hours = func.coalesce(Ticket.waiting_minutes, 0) / 60.0
    result = (db.session.query(func.avg(days * 24 - waiting_hours))
              .filter(Ticket.closed_at.isnot(None)).scalar())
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
    day_labels, day_counts = tickets_per_day()
    # 1st of this month at 00:00 (a full datetime: the column won't accept a plain date)
    month_start = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    top_this_month = count_by(Ticket.branch, Ticket.opened_at >= month_start, limit=5)
    power = count_by(Ticket.branch, Ticket.category == "Power")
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
        "day_labels": day_labels,
        "day_counts": day_counts,
        "top_this_month": top_this_month,           # list of (branch, count)
        "month_start": month_start,
        "power_labels": [row[0] for row in power],
        "power_counts": [row[1] for row in power],
        "repeats": top_repeat_problems(),
        "old_open": old_open_tickets(),
        "now": datetime.now(),
    }
