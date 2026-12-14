"""
serve.py - the ALWAYS-ON version of the app (started at boot by run-ticketing.cmd).

Difference from "python app.py": debug mode is OFF.
Debug mode is great while coding (auto-reload, error pages), but its error page
lets whoever sees it run Python code - so it must not run all day in the background.

While this is running on port 5000, develop on another port:
    $env:TICKETS_PORT = "5001"; python app.py
"""
from app import PORT, app

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=PORT, debug=False)
