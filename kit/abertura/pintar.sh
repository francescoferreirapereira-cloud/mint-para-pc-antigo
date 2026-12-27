#!/bin/sh
# O LightDM não abre a tela de senha se isto der erro ou demorar: por isso o limite de tempo e o "exit 0".
timeout -k 1 4 /usr/bin/python3 -I /usr/local/lib/kit-abertura/pintar.py >/dev/null 2>&1
exit 0
