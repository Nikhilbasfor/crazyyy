@echo off
cd /d "%~dp0"
echo Starting RankAI (Project 2) — AI Search Capture Engine on http://localhost:8080 ...
start "" http://localhost:8080
python -m app.main
pause
