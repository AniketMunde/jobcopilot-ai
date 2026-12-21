@echo off
cd /d %~dp0
if not exist .venv (
  py -m venv .venv
)
call .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m scripts.init_db
python -m streamlit run app/ui/streamlit_app.py --server.address 127.0.0.1
pause
