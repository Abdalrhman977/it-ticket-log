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

- Create, edit and close tickets (status: Open / In Progress / Closed)
- Closing a ticket fills in the close time automatically (editable)
- Branches and categories come from a config file, not the code
- Search and filter by branch, category, status, date range and text
- Dashboard: tickets per branch, per category and per month (charts),
  average time to resolve, top 5 repeat problems, open tickets older than 2 days
- Export the filtered list to CSV or Excel
- Automatic daily backup of the database (keeps the last 30)
- Runs only on the local machine (127.0.0.1)

## Screenshots

**Ticket list with filters**
![Ticket list](screenshots/ticket-list.png)

**New ticket form**
![New ticket](screenshots/new-ticket.png)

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
python seed_demo.py     # creates demo.db with 40 fake tickets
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
| `app.py` | Web pages, form checks, filters, exports |
| `models.py` | The ticket table |
| `reports.py` | SQL queries for the dashboard |
| `backup.py` | Daily database backup |
| `seed_demo.py` | Fills a demo database with fake tickets |
| `serve.py`, `run-ticketing.cmd` | Always-on mode |
| `templates/` | HTML pages |
| `config.example.yaml` | Example branches and categories |

## What I learned

- How Flask works: a URL calls a Python function, which returns an HTML page
- SQL with SQLAlchemy: `GROUP BY`, `HAVING`, `LIKE`, `AVG`, and reading the SQL it creates
- Always check form data on the server, not only in the browser
- `GET` forms for filters (the URL can be bookmarked), `POST` forms for saving
- `create_all()` does not change existing tables; new columns need `ALTER TABLE`
- Safe SQLite backups with `sqlite3.backup()` instead of copying the file
- Keeping real company data out of git with `.gitignore` and an example config
- Jinja runs `{% %}` tags even inside HTML comments, so use `{# #}` for template comments
