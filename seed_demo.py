"""
seed_demo.py - fill a SEPARATE demo database (demo.db) with fake tickets,
for screenshots and for trying the app without real data.

    python seed_demo.py

- Writes to demo.db, never to tickets.db.
- Uses the fake branch names from config.example.yaml.
- Refuses to run if demo.db already has tickets (delete demo.db to start over).

Then run the app on the demo data (PowerShell):
    $env:TICKETS_DB = "demo.db"; $env:TICKETS_CONFIG = "config.example.yaml"; python app.py
"""
import os
import random
import sys
from datetime import datetime, timedelta

# Must be set BEFORE "import app", because app.py reads them when it loads.
# (Plain assignment, not setdefault: the demo must never touch the real database.)
os.environ["TICKETS_DB"] = "demo.db"
os.environ["TICKETS_CONFIG"] = "config.example.yaml"

from app import CONFIG, DB_PATH, app  # noqa: E402  (import after setting env vars)
from models import Note, Ticket, db  # noqa: E402

TICKET_COUNT = 40
# "All branches" is only for routine tasks, so leave it out of random tickets
BRANCHES = [b for b in CONFIG["branches"] if b != "All branches"]
DAYS_BACK = 30

# Fake but realistic problems per category: (device, problem, fix, root cause)
SAMPLES = {
    "POS": [
        ("POS 1", "POS frozen on the payment screen", "Restarted the POS app", "App memory leak"),
        ("Card terminal", "Card terminal not connecting to POS", "Re-paired terminal with POS", "Terminal lost pairing"),
        ("POS 2", "Wrong prices on receipts", "Re-synced menu prices", "Price update not pushed"),
    ],
    "Network": [
        ("Router", "No internet in branch", "Restarted router; ISP fixed the line", "ISP outage"),
        ("Access point", "Staff Wi-Fi very slow", "Changed Wi-Fi channel", "Channel interference"),
        ("Router", "VPN to HQ down", "Re-created VPN tunnel", "Router settings reset after power cut"),
    ],
    "Camera/NVR": [
        ("Camera 3", "Camera offline", "Replaced PoE cable", "Damaged cable"),
        ("NVR", "NVR not recording", "Replaced faulty hard disk", "Disk failure"),
    ],
    "ERP": [
        ("Office PC", "Cannot log in to ERP", "Reset the user's password", "Password expired"),
        ("Office PC", "Stock transfer stuck in ERP", "Cleared the pending transaction", "Sync interrupted"),
    ],
    "PC": [
        ("Office PC", "PC very slow", "Removed startup apps and cleaned disk", "Disk almost full"),
        ("Office PC", "PC does not start", "Reseated RAM", "Loose RAM module"),
    ],
    "Printer": [
        ("Kitchen printer", "Kitchen printer not printing orders", "Cleared paper jam", "Paper jam"),
        ("Receipt printer", "Receipts printing very faint", "Replaced thermal paper roll", "Low-quality paper"),
    ],
    "Server": [
        ("Server", "Server not reachable from POS", "Restarted the server service", "Service stopped after update"),
    ],
    "Power": [
        ("Server", "Server shut down due to power cut", "Started the server after power came back", "No UPS"),
        ("Router", "Router off after power cut", "Turned the router back on", "No UPS on network rack"),
    ],
    "Other": [
        ("Phone", "Branch phone line dead", "Reported to the phone company", "Provider fault"),
    ],
}
# Requests: nothing is broken, someone asked for something
# (category, device, problem, fix, root cause)
REQUESTS = [
    ("ERP", "Office PC", "New employee needs an ERP user", "Created the user", "New employee (request)"),
    ("Network", "Phone", "Manager's phone needs Wi-Fi access", "Added the phone to the MAC filter", "New device (request)"),
    ("PC", "Laptop", "New laptop needs to be set up", "Installed Windows and the usual apps", "New laptop (request)"),
]
REPORTERS = ["Cashier", "Branch staff", "Kitchen staff", "Accountant", "Store manager"]

# Example timelines for the notes feature: each is a list of notes, oldest first
NOTE_STORIES = [
    ["Called the branch, device has no power light", "Asked the store manager to approve a replacement",
     "Replacement approved, ordered from vendor"],
    ["Checked cables, all fine", "Vendor says the part arrives in 3 days"],
    ["Remote session: issue reproduced", "Applied fix, asked staff to test during lunch rush"],
]


def make_ticket(rng, now):
    """Build one random-but-realistic ticket."""
    # About 1 in 5 tickets is a request, the rest are faults
    if rng.random() < 0.2:
        ticket_type = "Request"
        category, device, problem, fix, cause = rng.choice(REQUESTS)
    else:
        ticket_type = "Fault"
        category = rng.choice(list(SAMPLES))
        device, problem, fix, cause = rng.choice(SAMPLES[category])
    # The first 3 branches get extra tickets, so "top repeat problems" has data
    branch = rng.choice(BRANCHES[:3] * 3 + BRANCHES)
    opened = now - timedelta(days=rng.randint(0, DAYS_BACK - 1),
                             hours=rng.randint(0, 10), minutes=rng.randint(0, 59))

    # Most tickets are closed; a few are still being worked on or waiting
    status = rng.choices(["Closed", "In Progress", "Waiting", "Open"], weights=[75, 9, 8, 8])[0]
    closed = None
    if status == "Closed":
        closed = min(opened + timedelta(minutes=rng.randint(15, 60 * 24)), now)

    ticket = Ticket(
        branch=branch, category=category, ticket_type=ticket_type, device=device, problem=problem,
        fix=fix if status == "Closed" else "",
        root_cause=cause if status == "Closed" else "",
        status=status, opened_at=opened, closed_at=closed,
        time_spent_minutes=rng.choice([10, 15, 20, 30, 45, 60, 90]),
        reported_by=rng.choice(REPORTERS),
    )
    if status == "Waiting":
        ticket.waiting_since = min(opened + timedelta(hours=rng.randint(1, 6)), now)

    # About 1 in 4 tickets gets a small notes timeline
    if rng.random() < 0.25 or status == "Waiting":
        when = opened
        for text in rng.choice(NOTE_STORIES):
            when = min(when + timedelta(hours=rng.randint(1, 20)), now)
            ticket.notes.append(Note(text=text, created_at=when))
    return ticket


def make_routine(now, days_ago):
    """The daily close check, the same every morning."""
    opened = (now - timedelta(days=days_ago)).replace(hour=10, minute=0, second=0, microsecond=0)
    return Ticket(
        branch="HQ", category="Routine", ticket_type="Routine", device="All branches",
        problem="Daily close check: confirm every branch closed its period.",
        fix="All branches closed.", root_cause="(routine)", status="Closed",
        opened_at=opened, closed_at=opened + timedelta(minutes=10), time_spent_minutes=10)


def main():
    with app.app_context():
        if Ticket.query.count() > 0:
            sys.exit(f"STOP: {DB_PATH} already has tickets. Delete demo.db to start over.")
        rng = random.Random(2)   # fixed seed -> the same demo data every time
        now = datetime.now()
        db.session.add_all(make_ticket(rng, now) for _ in range(TICKET_COUNT))
        db.session.add_all(make_routine(now, d) for d in range(1, 6))
        db.session.commit()
        print(f"Added {Ticket.query.count()} demo tickets ({Note.query.count()} notes) to {DB_PATH}")


if __name__ == "__main__":
    main()
