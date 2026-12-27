#!/bin/bash
# Troca a tela de entrada e de bloqueio por uma no jeito do Windows: a hora, qualquer tecla abre a senha, o teclado
# numérico já vem ligado e ela entra sem Enter. Botão com Suspender, Reiniciar e Desligar.
# São duas telas: a do kit (tela.py) e, de reserva, a lightdm-gtk-greeter com as mesmas cores. Se a primeira falhar,
# o kit-tela abre a segunda no lugar, na hora.
# Rode com a sessão da pessoa aberta:
#   sudo ./instalar-bloqueio.sh NOME_DO_USUARIO
#   sudo ./instalar-bloqueio.sh --desfazer NOME_DO_USUARIO
# Pode rodar de novo quando quiser. Rode se a pessoa mudar o nome ou se criarem outra conta.
# SOCORRO, se a tela não abrir: Ctrl+Alt+F3, entrar com usuário e senha e digitar
#   sudo kit-tela-antiga
# Volta a tela do Mint e solta a sessão da pessoa com tudo aberto. Se ainda ficar preto: sudo reboot
set -u
[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }
AQUI="$(cd "$(dirname "$0")" && pwd)"
DATA="$(date +%Y%m%d-%H%M%S)"
SAIU="/var/lib/kit-visual-removido/$DATA"
SEAT=/etc/lightdm/lightdm.conf.d/90-kit-visual.conf
CONF=/etc/lightdm/lightdm-gtk-greeter.conf.d/90-kit-visual.conf
TEMA=/usr/share/themes/KitBloqueio
TELA=/usr/local/lib/kit-tela
ENTRADA=/usr/share/xgreeters/kit-tela.desktop
SOCORRO=/usr/local/sbin/kit-tela-antiga  # cópia deste arquivo: desfaz sem precisar da pasta do kit nem do nome
DESFAZER=0; QUEM=
if [ "$0" -ef "$SOCORRO" ]; then DESFAZER=1; QUEM="$(stat -c %U /var/lib/kit-visual)"
elif [ "${1:-}" = "--desfazer" ]; then DESFAZER=1; shift; fi
QUEM="${QUEM:-${1:-}}"
[ -n "$QUEM" ] && NUM="$(id -u -- "$QUEM" 2>/dev/null)" && [ "$NUM" -ge 1000 ] || { echo "Diga o usuário: sudo $0 [--desfazer] NOME_DO_USUARIO"; exit 1; }
CASA="$(getent passwd "$QUEM" | cut -d: -f6)"
[ -d "$CASA" ] || { echo "Não achei a pasta de $QUEM."; exit 1; }

guardar(){ [ -e "$1" ] && mkdir -p "$SAIU" && mv -f -- "$1" "$SAIU/$(echo "$1" | tr / _)"; return 0; }
por(){ # modo, origem, destino. A luz pode acabar no meio, e sem um destes arquivos inteiro não abre tela nenhuma: só troca o que mudou, e de uma vez
  cmp -s "$2" "$3" && chmod "$1" "$3" || { install -m "$1" "$2" "$3.novo" && sync "$3.novo" && mv -f -- "$3.novo" "$3"; }; }
tela_em_uso(){ lightdm --show-config 2>&1 | sed -n 's/.*greeter-session=//p' | tail -n 1; }
# o que é da pasta e da sessão da pessoa é feito como ela, nunca como root
como(){ runuser -u "$QUEM" -- env HOME="$CASA" XDG_RUNTIME_DIR="/run/user/$NUM" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$NUM/bus" "$@"; }

# um bloqueador só na entrada da pessoa. Guarda como estava antes e, ao desfazer, devolve
parte_dela(){ como bash -s -- "$1" "$DATA" <<'FIM'
INICIO="$HOME/.config/autostart"; ANTES="$HOME/.local/share/kit-bloqueio-antes"; FORA="$HOME/.local/share/kit-visual-removido/$2"
tirar(){ [ ! -e "$INICIO/$1.desktop" ] || { mkdir -p "$FORA" && mv -f -- "$INICIO/$1.desktop" "$FORA/"; }; }
esconder(){ tirar "$1"; mkdir -p "$INICIO"; printf '[Desktop Entry]\nType=Application\nName=%s\nExec=%s\nHidden=true\n' "$1" "$1" > "$INICIO/$1.desktop"; }
if [ "$1" = instalar ]; then
  if [ ! -d "$ANTES" ]; then
    T="$ANTES-$2"; mkdir -p "$T" || exit 1
    for n in xfce4-screensaver light-locker; do [ ! -e "$INICIO/$n.desktop" ] || cp -a -- "$INICIO/$n.desktop" "$T/" || exit 1; done
    xfconf-query -c xfce4-session -p /general/LockCommand > "$T/comando" 2>/dev/null
    mv -T -- "$T" "$ANTES" || exit 1
  fi
  esconder xfce4-screensaver; tirar light-locker
  xfconf-query -c xfce4-session -p /general/LockCommand -n -t string -s 'light-locker-command --lock' &&
  xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/lock-screen-suspend-hibernate -n -t bool -s false
else
  tirar xfce4-screensaver; tirar light-locker
  for n in xfce4-screensaver light-locker; do [ ! -e "$ANTES/$n.desktop" ] || cp -a -- "$ANTES/$n.desktop" "$INICIO/"; done
  # o light-locker continua instalado: sem isto os dois bloqueadores abririam juntos
  [ -e "$INICIO/light-locker.desktop" ] || grep -qs '^Hidden=true' "$INICIO/xfce4-screensaver.desktop" || esconder light-locker
  [ -S "$XDG_RUNTIME_DIR/bus" ] || exit 1
  if [ -s "$ANTES/comando" ]; then xfconf-query -c xfce4-session -p /general/LockCommand -n -t string -s "$(cat "$ANTES/comando")"
  else xfconf-query -c xfce4-session -p /general/LockCommand -r; fi
  xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/lock-screen-suspend-hibernate -r
  [ ! -d "$ANTES" ] || { mkdir -p "$FORA" && mv -- "$ANTES" "$FORA/"; }
fi
FIM
}

if [ "$DESFAZER" = 1 ]; then
  [ -e "$CONF" ] || [ -e "$SOCORRO" ] || { echo "A tela do kit não está instalada. Não mudei nada."; exit 0; }
  guardar "$SEAT"; guardar "$CONF"; guardar "$ENTRADA"; guardar "$TELA"
  # o pacote desta tela também se põe como padrão: se for o caso, aponta de volta para a do Mint
  [ "$(tela_em_uso)" = slick-greeter ] || [ ! -e /usr/share/xgreeters/slick-greeter.desktop ] || printf '[Seat:*]\ngreeter-session=slick-greeter\n' > "$SEAT"
  parte_dela desfazer && guardar "$SOCORRO" || echo "AVISO: não consegui devolver os ajustes da sessão de $QUEM. Rode de novo com a sessão da pessoa aberta."
  echo "Pronto: na próxima vez que ligar, volta a tela de entrada do Mint ($(tela_em_uso))."
  # sessão presa atrás de uma tela que não abre: solta e traz para a frente
  for s in $(loginctl list-sessions --no-legend | awk -v q="$QUEM" '$3 == q {print $1}'); do
    [ "$(loginctl show-session "$s" -p Type --value)" = x11 ] && loginctl unlock-session "$s" && loginctl activate "$s"
  done
  exit 0
fi

for p in lightdm lightdm-gtk-greeter light-locker; do
  dpkg-query -W -f='${Status}' $p 2>/dev/null | grep -q "ok installed" || FALTA="${FALTA:-} $p"
done
[ -n "${FALTA:-}" ] && { echo "Falta instalar:$FALTA"; echo "Rode: sudo apt install$FALTA"; exit 1; }
[ -S "/run/user/$NUM/bus" ] || { echo "Abra a sessão de $QUEM e rode de novo. Não mudei nada."; exit 1; }

install -d "$TEMA/gtk-3.0" /etc/lightdm/lightdm.conf.d /etc/lightdm/lightdm-gtk-greeter.conf.d
install -m644 "$AQUI/gtk.css" "$AQUI/cor-padrao.css" "$TEMA/gtk-3.0/"
install -m644 "$AQUI/index.theme" "$AQUI/pessoa.png" "$TEMA/"
# a lista de nomes só sabe alinhar na esquerda: mede o nome e calcula o espaço para ficar no meio, embaixo da foto
NOME="$(getent passwd "$QUEM" | cut -d: -f5 | cut -d, -f1)"
CONTAS="$(awk -F: '$3>=1000 && $3<60000 && $7!~/(nologin|false)$/' /etc/passwd | wc -l)"
python3 -I - "${NOME:-$QUEM}" "$CONTAS" >> "$TEMA/gtk-3.0/gtk.css" <<'FIM' || echo "AVISO: o nome vai ficar na esquerda, e não no meio."
import sys
import gi
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo
folha = Pango.Layout(PangoCairo.FontMap.get_default().create_context())
folha.set_text(sys.argv[1], -1)
def largura(px):
    letra = Pango.FontDescription("Ubuntu, Sans Medium")
    letra.set_absolute_size(px * Pango.SCALE)
    folha.set_font_description(letra)
    return folha.get_pixel_size()[0]
px = 26
while px > 14 and largura(px) > 306:
    px -= 1
print("\n#login_window #user_combobox button { font-size: %dpx; padding-left: %dpx; }" % (px, max(0, (338 - largura(px)) // 2 - 2)))
if int(sys.argv[2]) < 2:  # só uma pessoa: não precisa da seta de escolher
    print("#login_window #user_combobox arrow { -gtk-icon-source: none; }")
FIM
# a central grava aqui o fundo e a cor escolhida; só essa pessoa pode mudar
install -d -o "$QUEM" -g "$(id -gn "$QUEM")" -m755 /var/lib/kit-visual
[ -e /var/lib/kit-visual/fundo.png ] || como tee /var/lib/kit-visual/fundo.png < "$AQUI/../papel-de-parede.png" >/dev/null
por 755 "$AQUI/${0##*/}" "$SOCORRO"
por 644 "$AQUI/lightdm-gtk-greeter.conf" "$CONF"
# a tela do kit. Ela pode estar aberta agora
install -d -m755 "$TELA"
for a in tela.py tela.css cor-padrao.css pessoa.png kit-tela; do por "$([ "$a" = kit-tela ] && echo 755 || echo 644)" "$AQUI/$a" "$TELA/$a"; done
QUAL=kit-tela
if runuser -u lightdm -- env HOME=/var/lib/lightdm /usr/bin/python3 -I "$TELA/tela.py" --provar; then por 644 "$AQUI/kit-tela.desktop" "$ENTRADA"
else echo "AVISO: a tela do kit não abre neste sistema. Deixei a de reserva, que pede a senha com Enter."; QUAL=lightdm-gtk-greeter; fi
printf '[Seat:*]\ngreeter-session=%s\n' "$QUAL" > "$SEAT.novo" && sync "$SEAT.novo" && mv -f -- "$SEAT.novo" "$SEAT"

if [ "$(tela_em_uso)" != "$QUAL" ]; then
  echo "PAREI: outro arquivo em /etc/lightdm manda usar a tela \"$(tela_em_uso)\". Voltei como estava."
  guardar "$SEAT"; guardar "$CONF"; exit 1
fi
if ! parte_dela instalar; then
  echo "PAREI: não consegui guardar ou mudar os ajustes da sessão de $QUEM. Voltei a tela como estava."
  guardar "$SEAT"; guardar "$CONF"; exit 1
fi
# passa a cor e o fundo escolhidos na central para a tela de bloqueio
como python3 -I - <<'FIM'
import json, os, subprocess, sys
central = os.path.expanduser("~/.local/share/kit-visual/central-rapida.py")
try:
    ajustes = json.load(open(os.path.expanduser("~/.config/kit-visual.json")))
except (OSError, ValueError):
    ajustes = {}
if os.path.exists(central):
    subprocess.call([sys.executable, central, "--cor", ajustes.get("cor", "#2b69d9")] + (["--claro"] if ajustes.get("claro") else []))
FIM
echo "Pronto. Vale depois de reiniciar ou de sair da sessão e entrar de novo. Teste com Super+L."
echo "Para voltar à tela do Mint, ou se ela não abrir (Ctrl+Alt+F3, entrar com usuário e senha): sudo kit-tela-antiga"
