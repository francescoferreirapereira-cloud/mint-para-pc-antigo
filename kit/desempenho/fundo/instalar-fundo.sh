#!/bin/bash
# Tarefas de fundo só com o que sobra, e longe da hora em que o computador liga.
#   sudo ./instalar-fundo.sh            (pode rodar de novo)
#   sudo ./instalar-fundo.sh --desfazer
# Só cria arquivos em /etc/systemd/system. Não reinicia nem interrompe nada que esteja rodando.
set -u
FALHOU=0
[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }
AQUI="$(cd "$(dirname "$0")" && pwd)"
D=/etc/systemd/system; P=/usr/local/lib/kit-ligar
SERVICOS="apt-daily apt-daily-upgrade mintupdate-automation-upgrade plocate-updatedb updatedb man-db logrotate dpkg-db-backup fwupd-refresh fwupd systemd-tmpfiles-clean anacron update-notifier-download update-notifier-motd"
# relógio:minutos depois de ligar. Um de cada vez, em vez de todos juntos assim que a tela abre.
RELOGIOS="mintupdate-automation-upgrade:12 logrotate:20 dpkg-db-backup:22 plocate-updatedb:25 man-db:30 fwupd-refresh:40"
existe(){ [ -e "/usr/lib/systemd/system/$1" ] || [ -e "/lib/systemd/system/$1" ]; }

if [ "${1:-}" = "--desfazer" ]; then
  SAIU="/var/lib/kit-visual-removido/$(date +%Y%m%d-%H%M%S)-fundo"; mkdir -p "$SAIU" || exit 1
  for a in "$D"/*.service.d/kit-fundo.conf "$D"/*.timer.d/kit-relogio.conf "$D/kitfundo.slice" "$P/instalar-fundo.sh"; do
    [ -e "$a" ] && mv -f -- "$a" "$SAIU/$(echo "$a" | tr / _)"
  done
  systemctl daemon-reload
  echo "Pronto: voltou ao que era. O que saiu está em $SAIU."
  exit 0
fi

por(){ # modo, origem, destino. Sem bateria, a luz pode acabar no meio: só troca o que mudou, e de uma vez
  cmp -s "$2" "$3" && return 0; install -D -m "$1" "$2" "$3.novo" && sync "$3.novo" && mv -f -- "$3.novo" "$3"; }
por 755 "$AQUI/instalar-fundo.sh" "$P/instalar-fundo.sh" && por 644 "$AQUI/kitfundo.slice" "$D/kitfundo.slice" || exit 1
for s in $SERVICOS; do
  existe "$s.service" || continue
  por 644 "$AQUI/servico.conf" "$D/$s.service.d/kit-fundo.conf" || FALHOU=1
done
for r in $RELOGIOS; do
  n="${r%:*}"; m="${r#*:}"; existe "$n.timer" || continue
  a="$D/$n.timer.d/kit-relogio.conf"
  novo="# kit: $m minutos depois de ligar, e não logo que liga. Apagar este arquivo desfaz.
[Timer]
OnCalendar=
OnStartupSec=${m}min
RandomizedDelaySec=0
Persistent=false"
  [ "$(cat "$a" 2>/dev/null)" = "$novo" ] || { mkdir -p "${a%/*}" && echo "$novo" > "$a.novo" && sync "$a.novo" && mv -f -- "$a.novo" "$a"; } || FALHOU=1
done
systemctl daemon-reload || FALHOU=1
[ "$FALHOU" = 0 ] || { echo "Alguma parte não entrou. Para voltar: sudo $0 --desfazer"; exit 1; }
echo "Pronto. Vale por inteiro na próxima vez que ligar."
exit 0
