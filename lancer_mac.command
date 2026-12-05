#!/bin/bash
cd "$(dirname "$0")"
echo "Car Radar tourne. Laisse cette fenetre ouverte."
python3 bot.py --mode pc --boucle 5
