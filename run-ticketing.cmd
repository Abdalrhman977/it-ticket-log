@echo off
rem Runs the ticket app (serve.py) on 127.0.0.1:5000 and restarts it 10s after
rem it exits or crashes. Started at boot by the scheduled task \Ticketing\TicketLog.
rem Output goes to logs\app.log (look there if the app doesn't come up).
cd /d D:\ticketing
if not exist logs mkdir logs
:loop
echo ===== %date% %time% starting >> logs\app.log
venv\Scripts\python.exe serve.py >> logs\app.log 2>&1
echo ===== %date% %time% stopped (exit code %errorlevel%), restarting in 10s >> logs\app.log
rem "ping" is used as a 10-second wait: "timeout" can fail when there's no console
ping -n 11 127.0.0.1 >nul
goto loop
