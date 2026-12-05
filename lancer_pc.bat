@echo off
cd /d "%~dp0"
title Car Radar (PC)
echo Car Radar tourne. Laisse cette fenetre ouverte (tu peux la reduire).
python bot.py --mode pc --boucle 5 --sync-git
pause
