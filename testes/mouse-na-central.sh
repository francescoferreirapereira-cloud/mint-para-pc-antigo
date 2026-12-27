#!/bin/bash
# A central abre com o mouse parado em cima do botão dela e fecha quando ele sai?
#   sudo testes/mouse-na-central.sh        (precisa do laboratorio.sh; as fotos ficam em testes/saida/)
. "$(dirname "$0")/comum.sh"
montar; espera "o programa do mouse está ligado" 1 "$(pgrep -u 1097 -fc '^/usr/bin/python3 -I .*ao-passar\.py')"
dentro <<'FIM2'
vis(){ xdotool search --onlyvisible --name '^Central rápida$' 2>/dev/null | wc -l; }
vai(){ xdotool mousemove $1 $2; sleep ${3:-0}; }
vai 600 400 1; espera "longe do botão: nada" 0 "$(vis)"
vai 1340 20 .1; vai 600 400 2; espera "passou rápido por cima: nada" 0 "$(vis)"
vai 1340 20 4; espera "parou em cima: abre" 1 "$(vis)"
vai 1200 200 1.5; espera "com o mouse dentro dela: fica" 1 "$(vis)"
vai 400 500 1.5; espera "saiu: fecha" 0 "$(vis)"
vai 1340 20 .8; xdotool click 1; sleep 1.2; espera "clicou logo que abriu: fica" 1 "$(vis)"
vai 400 500 1.5; espera "saiu depois do clique: fica" 1 "$(vis)"
xdotool key XF86AudioLowerVolume; sleep 1; espera "tecla de volume com ela aberta: fica" 1 "$(vis)"
xdotool click 1; sleep 1; espera "clicou fora: fecha" 0 "$(vis)"
vai 1340 20; xdotool click 1; sleep 2; espera "clique direto: abre" 1 "$(vis)"
xdotool click 1; sleep 1; espera "clique de novo: fecha" 0 "$(vis)"
vai 400 500; python3 ~/.local/share/kit-visual/posicao.py --aplicar windows >/dev/null 2>&1; sleep 5
vai 1340 745 3; espera "barra embaixo, religada: abre" 1 "$(vis)"; import -window root /out/f.png
vai 400 300 1.5; espera "barra embaixo: saiu, fecha" 0 "$(vis)"
python3 ~/.local/share/kit-visual/posicao.py --aplicar embaixo >/dev/null 2>&1; sleep 4
setsid -f mousepad >/dev/null 2>&1; for _ in $(seq 40); do wmctrl -lx | grep -q mousepad && break; sleep .5; done; sleep 2
wmctrl -x -r mousepad -b add,fullscreen; sleep 2; vai 1340 15 2; espera "programa em tela cheia: nada" 0 "$(vis)"
FIM2
P=$(pgrep -u 1097 -f '^/usr/bin/python3 -I .*ao-passar\.py'); acordou(){ awk '/^voluntary/{print $2}' /proc/$P/status; }; A=$(acordou); sleep 10; espera "parado, não acorda nenhuma vez em 10 s" 0 $(($(acordou)-A))
echo "  memória dele: $(awk '/VmRSS/{print $2}' /proc/$P/status) KB"; fim
