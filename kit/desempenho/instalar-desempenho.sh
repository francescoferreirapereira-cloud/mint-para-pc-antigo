#!/bin/bash
# Memória, HD e processador. Só cria arquivos novos; não mexe em GRUB, fstab nem BIOS.
#   sudo ./instalar-desempenho.sh NOME_DO_USUARIO   (a pessoa que vai usar o notebook, mesmo que não seja administradora)
#   sudo ./instalar-desempenho.sh --desfazer
set -u
[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }
AQUI="$(cd "$(dirname "$0")" && pwd)"
JUNTO="ligar medir fundo" # pastas daqui de dentro, cada uma com o seu instalador
REGRA=/etc/sudoers.d/kit-modo-cpu
PARES="kit-zswap.conf:/etc/tmpfiles.d/kit-zswap.conf:644
90-kit-notebook.conf:/etc/sysctl.d/90-kit-notebook.conf:644
60-kit-disco.rules:/etc/udev/rules.d/60-kit-disco.rules:644
61-kit-energia.rules:/etc/udev/rules.d/61-kit-energia.rules:644
62-kit-pendrive.rules:/etc/udev/rules.d/62-kit-pendrive.rules:644
modo-cpu:/usr/local/sbin/modo-cpu:755
segundo-plano.conf:/etc/systemd/system/apt-daily.service.d/kit.conf:644
segundo-plano.conf:/etc/systemd/system/apt-daily-upgrade.service.d/kit.conf:644"

if [ "${1:-}" = "--desfazer" ]; then
  for a in $JUNTO; do bash "$AQUI/$a/instalar-$a.sh" --desfazer; done
  SAIU="/var/lib/kit-visual-removido/$(date +%Y%m%d-%H%M%S)"; mkdir -p "$SAIU"
  while IFS=: read -r _ destino _; do [ -e "$destino" ] && mv -f -- "$destino" "$SAIU/$(echo "$destino" | tr / _)"; done <<< "$PARES
:$REGRA:"
  systemctl daemon-reload; udevadm control --reload
  echo "Pronto. Reinicie para voltar tudo ao padrão."
  exit 0
fi

QUEM="${1:-}"
[ -n "$QUEM" ] && NUM="$(id -u -- "$QUEM" 2>/dev/null)" && [ "$NUM" -ge 1000 ] || { echo "Diga quem vai usar: sudo $0 NOME_DO_USUARIO"; exit 1; }
if swapon --noheadings --show=NAME | grep -q zram; then
  echo "PAREI: o zram está ligado. Com swap no HD ele atrapalha: desligue e tire o zram antes, depois rode de novo."
  exit 1
fi
swapon --noheadings --show=NAME | grep -q . || echo "AVISO: não há swap no HD. O zswap precisa dele para funcionar."
# nome com ponto: o sudo ignora o arquivo enquanto ele não foi conferido
sed "s/^USUARIO /$QUEM /" "$AQUI/kit-modo-cpu.sudoers" | install -D -o root -g root -m 440 /dev/stdin "$REGRA.novo"
visudo -cf "$REGRA.novo" >/dev/null || { echo "Arquivo do sudo com erro. Parei. Ele está em $REGRA.novo e não vale nada."; exit 1; }
mv -f -- "$REGRA.novo" "$REGRA"
while IFS=: read -r origem destino modo; do # sem bateria, a luz pode acabar no meio: só troca o que mudou, e de uma vez
  cmp -s "$AQUI/$origem" "$destino" || { install -D -o root -g root -m "$modo" "$AQUI/$origem" "$destino.novo" && sync "$destino.novo" && mv -f -- "$destino.novo" "$destino"; }
done <<< "$PARES"
systemd-tmpfiles --create /etc/tmpfiles.d/kit-zswap.conf
sysctl -q -p /etc/sysctl.d/90-kit-notebook.conf
systemctl daemon-reload; udevadm control --reload; udevadm trigger --subsystem-match=block --action=change
udevadm trigger --subsystem-match=power_supply --action=change; udevadm settle
echo "zswap: $(cat /sys/module/zswap/parameters/enabled) com $(cat /sys/module/zswap/parameters/compressor), até $(cat /sys/module/zswap/parameters/max_pool_percent)% da memória"
for d in /sys/block/sd*; do [ -e "$d" ] && echo "${d##*/}: $(cat "$d/queue/scheduler")"; done
g=/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor; [ -r $g ] && echo "processador: $(cat $g)"
echo "swappiness: $(cat /proc/sys/vm/swappiness)"
# Uma destas não entrar não estraga nada: o notebook segue como antes, e a central não fica pedindo a senha toda vez
for a in $JUNTO; do bash "$AQUI/$a/instalar-$a.sh" || echo "AVISO: a parte $a não entrou."; done
exit 0
