#!/bin/bash
# A tecla Windows: sozinha abre o menu, com outra tecla mexe nas janelas. E as teclas de print. Precisa do laboratorio.sh
. "$(dirname "$0")/comum.sh"
montar
cat > "$R/out/janela.py" <<'FIM2'
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
janela, campo = Gtk.Window(title="Janela de teste", default_width=500, default_height=300), Gtk.Entry()
janela.add(Gtk.Box())
janela.get_child().add(campo)
campo.connect("changed", lambda *_: open("/tmp/escrito.txt", "w").write(campo.get_text()))
janela.connect("destroy", Gtk.main_quit)
janela.show_all()
Gtk.main()
FIM2
dentro <<'FIM2'
menu(){ sleep 1.2; xdotool search --onlyvisible --name "Whisker Menu" 2>/dev/null | wc -l; }
estado(){ sleep .8; xprop -id $J _NET_WM_STATE | grep -o "$1" | sort -u | tr '\n' ' '; }
lugar(){ sleep .8; xdotool getwindowgeometry --shell $J | awk -F= '/^X=/{x=$2} /^WIDTH=/{l=$2} END {print (x < 20 ? "esquerda" : x > 660 ? "direita" : "meio"), (l > 640 && l < 690 ? "metade" : l > 1200 ? "inteira" : "solta")}'; }
xdotool mousemove 700 600; : > /tmp/escrito.txt; setsid -f python3 /out/janela.py >/dev/null 2>&1; for _ in $(seq 40); do J=$(xdotool search --onlyvisible --name '^Janela de teste$' | tail -1); [ -n "$J" ] && break; sleep .2; done; sleep 1
echo "Sozinha"
xdotool key super; espera "abre o menu" 1 "$(menu)"; xdotool key super; espera "de novo fecha" 0 "$(menu)"
xdotool key Super_R; espera "a da direita também abre" 1 "$(menu)"; xdotool key Escape; espera "Esc fecha" 0 "$(menu)"
echo "Com outra tecla"; xdotool windowactivate --sync $J
xdotool keydown ctrl key super keyup ctrl; espera "Ctrl + Windows não abre o menu" 0 "$(menu)"
xdotool key super+Left; espera "seta para a esquerda: metade" "esquerda metade" "$(lugar)"; xdotool key super+Right; espera "seta para a direita: metade" "direita metade" "$(lugar)"
xdotool key super+Up; espera "seta para cima: tela cheia" "MAXIMIZED_HORZ MAXIMIZED_VERT " "$(estado 'MAXIMIZED_[A-Z]*')"; espera "nenhuma abriu o menu" 0 "$(menu)"
xdotool key super+d; espera "D: mostra a área de trabalho" "HIDDEN " "$(estado HIDDEN)"; xdotool key super+d; espera "D de novo: volta" "" "$(estado HIDDEN)"
xdotool windowactivate --sync $J; xdotool keydown super; sleep .3; xdotool click 1; sleep .2; xdotool keyup super; espera "com um clique no meio não abre o menu" 0 "$(menu)"
xdotool windowactivate --sync $J; sleep .3; xdotool type --delay 40 'abc 123'; sleep .5; espera "o teclado continua solto" "abc 123" "$(cat /tmp/escrito.txt)"
xdotool key super+Down; espera "seta para baixo: esconde" "HIDDEN " "$(estado HIDDEN)"
xdotool key super+a; sleep 3; espera "A: abre a central" 1 "$(xdotool search --onlyvisible --name '^Central rápida$' 2>/dev/null | wc -l)"; xdotool key Escape; sleep 1
xdotool key super+i; for _ in $(seq 40); do sleep .25; wmctrl -l | grep -q ' Configurações$' && break; done; espera "I: abre as Configurações" 1 "$(wmctrl -l | grep -c ' Configurações$')"; wmctrl -c Configurações; espera "e nada disso abriu o menu" 0 "$(menu)"
echo "Computador lento: o programa da tecla demora a acordar e quem encaixa as janelas demora 0,8 s"
presas(){ python3 -c 'import ctypes as c; X = c.CDLL("libX11.so.6"); X.XOpenDisplay.restype = c.c_void_p; b = c.create_string_buffer(32); X.XQueryKeymap(c.c_void_p(X.XOpenDisplay(None)), b); print(*[n for n in range(256) if b.raw[n >> 3] >> (n & 7) & 1])'; }
A=$(pgrep -u 1097 -f kit-visual/ao-passar.py); X=$(pgrep -u 1097 -x xfwm4); wmctrl -ia $J; sleep .5
for s in "Left esquerda" "Right direita"; do kill -STOP $A; xdotool key super+${s% *}; kill -STOP $X; kill -CONT $A; sleep .8; kill -CONT $X; espera "encaixa na ${s#* }" "${s#* } metade" "$(lugar)"; espera "a seta não fica presa" "" "$(presas)"; done
echo "Tecla que já tem dono"
c="xfconf-query -c xfce4-keyboard-shortcuts -p /commands/custom/Super_L"; $c -n -t string -s xfce4-popup-whiskermenu; sleep 1
xdotool key super; espera "o atalho do Xfce continua abrindo, uma vez só" 1 "$(menu)"; xdotool key Escape; $c -r; sleep 1
xdotool key super; espera "sem o atalho, volta a ser do kit" 1 "$(menu)"; $c -n -t string -s xfce4-popup-whiskermenu; xdotool key Escape; sleep .5; kill $A; sleep 1.5
xdotool key super; espera "saiu (como ao voltar para a versão 5): o atalho do Xfce assume" 1 "$(menu)"; xdotool key Escape
echo "Print"
P=$(xdg-user-dir PICTURES)/Prints; quantos(){ ls "$P"/*.png 2>/dev/null | wc -l; }
xdotool key Print; sleep 4; espera "guardou uma foto" 1 "$(quantos)"; espera "do tamanho da tela" "1366x768" "$(identify -format %wx%h "$P"/*.png)"
xdotool key super+Print; sleep 4; espera "Windows + Print também" 2 "$(quantos)"
xdotool key super+shift+s; sleep 2; xdotool mousemove 300 300 mousedown 1; sleep .3; xdotool mousemove 500 450; sleep .3; xdotool mouseup 1; sleep 4; espera "um pedaço" 3 "$(quantos)"; F="$(ls -t "$P"/*.png | head -1)"; espera "do tamanho que ela marcou" "sim" "$(identify -format '%w %h' "$F" | awk '{print ($1 > 190 && $1 < 210 && $2 > 140 && $2 < 160) ? "sim" : $0}')"
xdotool key super+shift+s; sleep 2; xdotool key Escape; sleep 3; espera "Esc desiste e não guarda" 3 "$(quantos)"
sleep 10; espera "nada fica ligado" "" "$(pgrep -af 'tirar-print|xfce4-screenshooter')"
FIM2
fim
