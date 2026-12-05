@echo off
cd /d "%~dp0"
echo Installation de Car Radar...
python -m pip install -r requirements.txt
python -m playwright install chromium
echo.
echo Termine ! Lance maintenant lancer_pc.bat
pause
