@echo off
chcp 65001 >nul
echo 보고서 AI 앱을 시작합니다...
python -m pip install -r requirements.txt
python app.py
pause
