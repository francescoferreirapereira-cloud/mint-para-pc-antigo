#!/bin/sh
# Ligar mais rápido. Só cria arquivos novos em /etc/systemd e /usr/local; não mexe em GRUB, fstab, initramfs nem em arquivo de pacote.
#   sudo ./instalar-ligar.sh              instala (pode rodar de novo). Vale na próxima vez que ligar.
#   sudo ./instalar-ligar.sh --desfazer   volta tudo ao que era
set -u
[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }
AQUI="$(cd "$(dirname "$0")" && pwd)"; S=/etc/systemd/system; P=/usr/local/lib/kit-ligar; D=/var/lib/kit-ligar
DEPOIS="cups cups-browsed thermald irqbalance unattended-upgrades blueman-mechanism"
NOSSOS="kit-depois.service kit-adiantar.service kit-ligar-comecou.service kit-ligar-chegou.service"
ENTRAR="$S/systemd-user-sessions.service"
tirar(){ [ -e "$1" ] || return 0; mkdir -p "$FORA"; mv -f -- "$1" "$FORA/$(echo "$1" | tr / _)"; }
por(){ # modo, origem, destino. Sem bateria, a luz pode acabar no meio: só troca o que mudou, e de uma vez
  cmp -s "$2" "$3" && return 0; install -D -m "$1" "$2" "$3.novo" && sync "$3.novo" && mv -f -- "$3.novo" "$3"; }
if [ "${1:-}" = "--desfazer" ]; then
  FORA="/var/lib/kit-visual-removido/ligar-$(date +%Y%m%d-%H%M%S)"
  grep -qs '^# kit:' "$ENTRAR" && tirar "$ENTRAR" # o primeiro a sair: é dele que depende poder entrar
  systemctl disable kit-adiantar.service kit-ligar-comecou.service kit-ligar-chegou.service 2>/dev/null
  for a in $NOSSOS; do tirar "$S/$a"; done
  for u in $DEPOIS; do tirar "$S/$u.service.d/kit-depois.conf"; done
  if [ -e "$D/udisks-estava-ligado" ]; then systemctl enable udisks2.service 2>/dev/null; tirar "$D/udisks-estava-ligado"; fi
  for a in achados lista-1 lista-2 lista-1.velha lista-2.velha; do tirar "$D/$a"; done
  for a in kit-adiantar kit-ligar-guarda vez instalar-ligar.sh; do tirar "$P/$a"; done
  systemctl daemon-reload; sync
  echo "Pronto: a ligada volta ao jeito de antes na próxima vez."
  exit 0
fi
# Se já deu errado neste computador e o vigia tirou, não põe de novo. Conserto novo ganha outro número no arquivo vez
cmp -s "$AQUI/vez" "$D/voltou-sozinho" && { echo "AVISO: ligar mais rápido já não deu certo aqui. Fica como está."; exit 0; }
for a in $NOSSOS depois.conf entrar-sem-esperar-rede.service kit-adiantar kit-ligar-guarda vez; do
  [ -s "$AQUI/$a" ] || { echo "Falta o arquivo $a. Não mudei nada."; exit 1; }; done
install -d -m755 "$P" "$D"
for a in instalar-ligar.sh kit-adiantar kit-ligar-guarda; do por 755 "$AQUI/$a" "$P/$a" || exit 1; done; por 644 "$AQUI/vez" "$P/vez" || exit 1
for a in $NOSSOS; do por 644 "$AQUI/$a" "$S/$a" || exit 1; done
for u in $DEPOIS; do [ ! -e "/usr/lib/systemd/system/$u.service" ] || por 644 "$AQUI/depois.conf" "$S/$u.service.d/kit-depois.conf"; done
# o udisks2 (pendrive e discos) abre sozinho quando a área de trabalho pede
if systemctl is-enabled --quiet udisks2.service 2>/dev/null && [ -e /usr/share/dbus-1/system-services/org.freedesktop.UDisks2.service ]; then
  : > "$D/udisks-estava-ligado"; systemctl disable udisks2.service 2>/dev/null; fi
echo 0 > "$D/conta"; systemctl daemon-reload
systemctl enable kit-adiantar.service kit-ligar-comecou.service kit-ligar-chegou.service 2>/dev/null
# Por último, com o vigia já de pé. Um arquivo vazio aqui desligaria o serviço, e ninguém entraria: por isso a troca é de uma vez só.
# Só troca se o do pacote for o que nós conhecemos: se um dia mudar, fica o do pacote
igual(){ grep -E '^(Type|RemainAfterExit|Exec|After)' "$1" 2>/dev/null | sed 's/ network\.target//'; }
if [ "$(igual /usr/lib/systemd/system/systemd-user-sessions.service)" = "$(igual "$AQUI/entrar-sem-esperar-rede.service")" ]; then
  if [ ! -e "$ENTRAR" ] || grep -q '^# kit:' "$ENTRAR"; then por 644 "$AQUI/entrar-sem-esperar-rede.service" "$ENTRAR"; fi
else echo "AVISO: o serviço de entrada deste sistema é diferente. Deixei o dele."; fi
systemctl daemon-reload
if [ "$(systemctl show -p LoadState --value systemd-user-sessions.service)" != loaded ] || [ -z "$(systemctl list-dependencies lightdm.service --no-pager 2>/dev/null)" ]; then
  echo "PAREI: o sistema não aceitou. Voltando."; exec /bin/sh "$0" --desfazer; fi
sync
echo "Pronto. Vale na próxima vez que ligar. A leitura adiantada começa na terceira."
