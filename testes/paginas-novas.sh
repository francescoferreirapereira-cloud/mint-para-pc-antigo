#!/bin/bash
# Papel de parede no botão direito, Arrumar a barra, Fechar programa travado (Ctrl + Alt + Del), Volume de cada programa e Sobre este notebook, no laboratório.
#   sudo testes/paginas-novas.sh      As fotos ficam em testes/saida/
. "$(dirname "$0")/comum.sh"
CONF='setsid -f /usr/bin/python3 -I ~/.local/share/kit-visual/ligeiro.py ~/.local/share/kit-visual/configuracoes.py'
J='/usr/bin/python3 -I ~/.local/share/kit-visual/janelas.py'
fecha(){ x 'pkill -f "kit-visual/[c]onfiguracoes.py"; sleep 1; true' >/dev/null; }
tem(){ x "$J" | python3 -c 'import json,sys; print(sum(1 for j in json.loads(sys.stdin.read().strip().splitlines()[-1]) if sys.argv[1] in (j["programa"]+j["titulo"]).lower()))' "$1"; }
montar
echo "Botão direito na área de trabalho"
espera "o item novo entrou, e os do Mint ficaram" "1 $(($(grep -c '<action>' "$R/etc/xdg/Thunar/uca.xml")+1))" "$(grep -o 'kit-papel-de-parede' "$H/.config/Thunar/uca.xml" | wc -l) $(grep -o '<action>' "$H/.config/Thunar/uca.xml" | wc -l)"
x 'pkill -x xfdesktop; sleep 1; setsid -f xfdesktop >/dev/null 2>&1; sleep 4; xdotool mousemove 900 600 click 3; sleep 2; true'; foto "botao direito"
x 'xdotool key Escape; sleep 1; bash ~/Downloads/kit-notebook/montar-visual.sh >/dev/null 2>&1; true'; espera "montar de novo não repete" 1 "$(grep -o 'kit-papel-de-parede' "$H/.config/Thunar/uca.xml" | wc -l)"
echo "Arrumar a barra, e o risquinho da dock escondida"
IDS='xfconf-query -c xfce4-panel -p /panels/panel-3/plugin-ids | tail -n +3 | tr "\n" " "; xfconf-query -c xfce4-panel -p /plugins/plugin-3'
ANTES="$(x "$IDS" | tail -1)" # o relógio some como no "Remover" do botão direito
x 'xfce4-panel --quit; sleep 2; xfconf-query -c xfce4-panel -p /panels/panel-3/plugin-ids -r; xfconf-query -c xfce4-panel -n -p /panels/panel-3/plugin-ids -t int -s 2 -t int -s 21
   xfconf-query -c xfce4-panel -p /plugins/plugin-3 -r -R; setsid -f xfce4-panel >/dev/null 2>&1; sleep 6; true'
x "$CONF 'Barra e dock' >/out/conf.log 2>&1; sleep 7; xdotool mousemove 1102 587; sleep .5; true"; foto "arrumar 1"; x 'xdotool click 1; sleep 9; true'; foto "arrumar 2"
espera "o relógio voltou" "$ANTES" "$(x "$IDS" | tail -1)"; espera "sem erro" "" "$(grep -i 'erro\|traceback' "$R/out/conf.log")"
COR="$(sed -n 's/.*"cor": *"#\([0-9a-f]*\)".*/\1/p' "$H/.config/kit-visual.json" | tr a-f A-F)"
x 'wmctrl -r Configurações -b add,maximized_vert,maximized_horz; sleep 1; xdotool mousemove 700 300; sleep 4; true'; foto "risquinho"
espera "com a janela cheia, o risquinho está lá" "#$COR" "$(convert "$R/out/f.png" -crop 1x1+683+766 -depth 8 txt:- | grep -o '#[0-9A-F]\{6\}' | head -1)"; fecha
DE="$R/usr/share/icons/hicolor/scalable/apps"; mkdir -p "$DE"; [ -e "$DE/nm-no-connection-symbolic.svg" ] || echo '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"/>' > "$DE/nm-no-connection-symbolic.svg"
espera "sem rede, o desenho do Wi-Fi é o do kit" /home/maria "$(x 'python3 -c "
import gi; gi.require_version(\"Gtk\", \"3.0\")
from gi.repository import Gtk
print(Gtk.IconTheme.get_default().lookup_icon(\"nm-no-connection-symbolic\", 18, 0).get_filename()[:11])"' | tail -1)"
echo "Fechar programa travado"
x 'cd ~; echo oi > a.txt; setsid -f mousepad a.txt >/dev/null 2>&1; setsid -f thunar ~ >/dev/null 2>&1; sleep 6; true'
espera "a barra, a dock e a área de trabalho não entram na lista" 2 "$(x "$J" | python3 -c 'import json,sys; print(len(json.loads(sys.stdin.read().strip().splitlines()[-1])))')"
x 'kill -STOP $(pgrep -u maria -x mousepad); xdotool key ctrl+alt+Delete; sleep 9; true'; foto "travado 1"
espera "Ctrl + Alt + Del abre a página, e ela não se lista" "1 2" "$(x 'pgrep -fc "kit-visual/[c]onfiguracoes.py Fechar"' | tail -1) $(($(tem mousepad)+$(tem thunar)))"
N="$(x "$J" | python3 -c 'import json,sys; print(next(j["janela"] for j in json.loads(sys.stdin.read().strip().splitlines()[-1]) if "mousepad" in j["programa"].lower()))')"
x "$J fechar $N; sleep 2"; espera "travado, não fecha por bem" 1 "$(tem mousepad)"
x "$J forcar $N; sleep 2"; espera "forçar fecha" 0 "$(tem mousepad)"; espera "e o outro continua" 1 "$(tem thunar)"
N="$(x "$J" | python3 -c 'import json,sys; print(next(j["janela"] for j in json.loads(sys.stdin.read().strip().splitlines()[-1]) if "thunar" in j["programa"].lower()))')"
x "$J fechar $N; sleep 2"; espera "o que não travou fecha por bem" 0 "$(tem thunar)"; x "$J forcar $N"; espera "janela que já fechou não dá erro" 0 "$(x "$J forcar $N; echo \$?" | tail -1)"; fecha
echo "Volume de cada programa"
mkdir -p "$R/out/bin"; cat > "$R/out/bin/pactl" <<'P'
#!/bin/sh
case "$*" in *sink-inputs*) [ -e /out/tocando ] && cat /out/tocando || echo '[]';; subscribe) while [ ! -e /out/toca ]; do sleep .3; done; echo "Event 'new' on sink-input #7"; sleep 60;; set-sink-input-volume*) echo "$*" >> /out/pedidos;; *) exit 1;; esac
P
chmod 755 "$R/out/bin/pactl"; chmod 777 "$R/out"; for a in tocando toca pedidos; do velho "$R/out/$a"; done
x "PATH=/out/bin:\$PATH $CONF 'Volume de cada programa' >/out/conf.log 2>&1; sleep 7; true"; foto "volume 1 nada"
echo '[{"index":7,"volume":{"front-left":{"value_percent":"60%"},"front-right":{"value_percent":"60%"}},"properties":{"application.name":"Firefox"}},{"index":8,"volume":{"mono":{"value_percent":"100%"}},"properties":{"application.name":"Firefox"}},{"index":9,"volume":{"mono":{"value_percent":"35%"}},"properties":{"application.name":"Celluloid"}}]' > "$R/out/tocando"; : > "$R/out/toca"
sleep 3; foto "volume 2 tocando"; espera "sem erro" "" "$(grep -i 'erro\|traceback' "$R/out/conf.log")"; fecha
echo "Sobre este notebook"
mkdir -p "$R/var/lib/kit-medidas"; printf '2026-12-26_16:50 senha=51.7 rapido=nao (de antes)\n2026-12-28_10:00 sysinit=9 senha=38.2 senha_na_tela=41.0 rapido=sim\n' > "$R/var/lib/kit-medidas/resumo.txt"
x "$CONF 'Sobre este notebook' >/out/conf.log 2>&1; sleep 7; true"; foto "sobre"; espera "sem erro" "" "$(grep -i 'erro\|traceback' "$R/out/conf.log")"; fecha; velho "$R/var/lib/kit-medidas"
espera "todas as páginas abrem" 0 "$(x "/usr/bin/python3 -I ~/.local/share/kit-visual/configuracoes.py --provar; echo \$?" | tail -1)"
x 'bash ~/Downloads/kit-notebook/montar-visual.sh --desfazer' | tail -n 2; espera "desfazer tira o item e deixa os do Mint" "0 $(grep -c '<action>' "$R/etc/xdg/Thunar/uca.xml")" "$(grep -o 'kit-papel-de-parede' "$H/.config/Thunar/uca.xml" | wc -l) $(grep -o '<action>' "$H/.config/Thunar/uca.xml" | wc -l)"
fim
