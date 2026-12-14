"""
backup.py - Stage 4: copy the SQLite database to the backups folder.

The app calls make_daily_backup() automatically (see app.py, daily_backup).
You can also run it by hand:     python backup.py
"""
import glob
import os
import sqlite3
from datetime import date

# Remember the last day we checked, so we don't touch the disk on every click.
_last_checked = None


def make_daily_backup(db_path, backup_dir, keep=30):
    """
    Make today's backup if it doesn't exist yet, then delete old ones
    so only the newest `keep` backups remain.
    Returns the backup file path, or None if nothing was done.
    """
    global _last_checked
    today = date.today()
    if _last_checked == today or not os.path.exists(db_path):
        return None
    _last_checked = today

    os.makedirs(backup_dir, exist_ok=True)
    # Name like  tickets-2026-12-13.db   (the date in the name makes sorting easy)
    stem = os.path.splitext(os.path.basename(db_path))[0]
    target = os.path.join(backup_dir, f"{stem}-{today:%Y-%m-%d}.db")

    made = None
    if not os.path.exists(target):
        # Why not just copy the file? If the app is writing at that moment,
        # a plain copy can be half-written. SQLite's backup() copies safely.
        src = sqlite3.connect(db_path)
        dst = sqlite3.connect(target)
        with dst:
            src.backup(dst)
        src.close()
        dst.close()
        made = target

    # Keep only the newest `keep` files. Names contain YYYY-MM-DD, so sorting
    # the names alphabetically also sorts them by date (oldest first).
    backups = sorted(glob.glob(os.path.join(backup_dir, f"{stem}-????-??-??.db")))
    for old in backups[:-keep]:
        os.remove(old)

    return made


if __name__ == "__main__":
    # Manual run: back up the normal database.
    here = os.path.dirname(os.path.abspath(__file__))
    result = make_daily_backup(os.path.join(here, "tickets.db"), os.path.join(here, "backups"))
    print(f"Backup made: {result}" if result else "Today's backup already exists (or no database yet).")
