#!/bin/bash
cd "$(dirname "$0")"
echo "Installation de Car Radar..."
python3 -m pip install -r requirements.txt
python3 -m playwright install chromium
echo "Termine ! Lance maintenant lancer_pc.command"
