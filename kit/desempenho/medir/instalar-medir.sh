#!/bin/sh
# Anota quanto o notebook demora para ligar, uma vez por ligada, e sai. Aparece no relatório da página Atualizações.
#   sudo ./instalar-medir.sh              começa a anotar (pode rodar de novo). Vale na próxima vez que ligar.
#   sudo ./instalar-medir.sh --desfazer   para de anotar (as medidas ficam)
set -u
[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }
AQUI="$(cd "$(dirname "$0")" && pwd)"; S=/etc/systemd/system; P=/usr/local/lib/kit-ligar
if [ "${1:-}" = "--desfazer" ]; then
  FORA="/var/lib/kit-visual-removido/medir-$(date +%Y%m%d-%H%M%S)"; mkdir -p "$FORA"
  systemctl disable --now kit-medir-ligada.timer 2>/dev/null
  for a in "$S/kit-medir-ligada.service" "$S/kit-medir-ligada.timer" "$P/kit-medir-ligada" "$P/instalar-medir.sh"; do [ ! -e "$a" ] || mv -f -- "$a" "$FORA/"; done
  systemctl daemon-reload; echo "Pronto: não anota mais o tempo de ligar."; exit 0
fi
por(){ # modo, origem, destino. Sem bateria, a luz pode acabar no meio: só troca o que mudou, e de uma vez
  cmp -s "$2" "$3" && return 0; install -D -m "$1" "$2" "$3.novo" && sync "$3.novo" && mv -f -- "$3.novo" "$3"; }
por 755 "$AQUI/instalar-medir.sh" "$P/instalar-medir.sh" && por 755 "$AQUI/kit-medir-ligada" "$P/kit-medir-ligada" &&
  por 644 "$AQUI/kit-medir-ligada.service" "$S/kit-medir-ligada.service" && por 644 "$AQUI/kit-medir-ligada.timer" "$S/kit-medir-ligada.timer" || exit 1
systemctl daemon-reload && systemctl enable kit-medir-ligada.timer 2>/dev/null || exit 1
echo "Pronto. Anota a partir da próxima vez que ligar."
