# IT Ticket Log

A small web app to log and track IT support issues for a multi-branch business.

## The problem

I am the IT support person for a business with many branches, a head office,
a factory and a warehouse. There was no ticketing system: issues came in by
phone, and nothing was written down. That made it hard to answer simple questions:
Which branch has the most problems? What keeps breaking? How long do fixes take?

## What it does

When a branch calls, I log the issue: branch, category, device, problem,
fix and root cause. The app keeps the history and shows a dashboard,
so I can spot repeat problems and fix the real cause.

## Features

**Logging tickets**
- Types: **Fault** (something broke) / **Request** (someone asked) / **Routine** (daily work), so routine work does not hide the real fault numbers
- Statuses: Open / In Progress / **Waiting** (on a purchase, approval or vendor) / Closed
- **Quick fill** buttons for common issues (e.g. "Power cut"), defined in the config file
- **Duplicate** a ticket: same issue at another branch = change the branch and save
- **Duplicate warning**: same branch and device within 2 hours = shows the earlier ticket and asks before saving
- Device and "reported by" boxes suggest values from the config, but you can type anything
- **Notes timeline** on each ticket ("asked manager", "part ordered"...) with timestamps
- Spellcheck on text fields

**Closing**
- A ticket cannot be closed without a **root cause** and the **time spent**, because the stats are useless without them
- **Quick close** button on the list
- Smart times: if you enter the time spent, the close time is worked out, and the other way round
- Time spent in Waiting is not counted in the time-to-resolve stats

**Finding things**
- Unfinished tickets pinned at the top, with colour badges per status
- Search and filter by branch, category, type, status, date range and text
- Keyboard shortcut: **N** = new ticket

**Dashboard**
- Tickets per branch, per category, per month and per day (last 7 days)
- Top branches this month, top 5 repeat problems, open tickets older than 2 days
- Average time to resolve
- **Power tickets per branch**: shows which branches need a UPS

**Data**
- Export the filtered list to CSV or Excel
- Automatic daily backup of the database (keeps the last 30)
- Branches, categories, devices and quick-fill templates live in a config file, not the code
- Runs only on the local machine (127.0.0.1)

## Screenshots

**Ticket list**: unfinished tickets on top, colour badges, Duplicate / Close buttons
![Ticket list](screenshots/ticket-list.png)

**New ticket**: quick-fill buttons for common issues
![New ticket](screenshots/new-ticket.png)

**A ticket in Waiting, with its notes timeline**
![Ticket with notes](screenshots/ticket-notes.png)

**Dashboard**
![Dashboard](screenshots/dashboard.png)

*(All data in the screenshots is fake demo data.)*

## Tech stack

- Python + Flask (web app)
- SQLite + SQLAlchemy (database)
- Bootstrap 5 (page design)
- Chart.js (charts)
- openpyxl (Excel export), PyYAML (config file)

## How to run

Windows PowerShell, Python 3.11 or newer:

```powershell
git clone https://github.com/Abdalrhman977/it-ticket-log.git
cd it-ticket-log

python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

copy config.example.yaml config.yaml   # optional: put your own branch names in config.yaml
python app.py
```

Open http://127.0.0.1:5000. The database (`tickets.db`) is created on first run.
If `config.yaml` is missing, the app uses `config.example.yaml`.

### Try it with demo data

```powershell
python seed_demo.py     # creates demo.db with 45 fake tickets and notes
$env:TICKETS_DB = "demo.db"; $env:TICKETS_CONFIG = "config.example.yaml"; python app.py
```

The demo uses its own database, so it never mixes with real tickets.

### Run at Windows startup (optional)

`run-ticketing.cmd` starts `serve.py` (debug off), restarts it if it crashes,
and writes a log to `logs\app.log`. Add it as a scheduled task that runs at startup.
Edit the folder path inside the file first.

## Project files

| File | What it does |
|---|---|
| `app.py` | Web pages, form checks, close rules, filters, exports |
| `models.py` | The ticket and note tables |
| `reports.py` | SQL queries for the dashboard |
| `backup.py` | Daily database backup |
| `seed_demo.py` | Fills a demo database with fake tickets |
| `serve.py`, `run-ticketing.cmd` | Always-on mode |
| `templates/` | HTML pages |
| `config.example.yaml` | Example branches, categories, devices and quick-fill templates |

## What I learned

- How Flask works: a URL calls a Python function, which returns an HTML page
- SQL with SQLAlchemy: `GROUP BY`, `HAVING`, `LIKE`, `AVG`, and reading the SQL it creates
- Always check form data on the server, not only in the browser
- `GET` forms for filters (the URL can be bookmarked), `POST` forms for saving
- `create_all()` does not change existing tables; new columns need `ALTER TABLE`
  (and a backup first)
- One-to-many tables: each note stores the id of its ticket (a foreign key)
- Sorting with SQL `CASE` (unfinished tickets first) and filling in missing days for charts
- Changing data must be a `POST` (a button in a form), never a plain link
- Safe SQLite backups with `sqlite3.backup()` instead of copying the file
- Keeping real company data out of git with `.gitignore` and an example config
- Jinja runs `{% %}` tags even inside HTML comments, so use `{# #}` for template comments
