@echo off
cd /d %~dp0
if not exist .venv (
  py -m venv .venv
)
call .venv\Scripts\activate
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py -m scripts.init_db
uvicorn app.main:app --reload --port 8000
pause
