#!/bin/bash
# Deixa o botão "Atualizações" da central mexer também na parte do sistema, sempre com a senha.
#   sudo ./instalar-atualizador.sh NOME_DO_USUARIO
#   sudo ./instalar-atualizador.sh --desfazer
# Coloca três arquivos: o programa kit-sistema, a chave que confere as assinaturas e o texto da janela de senha.
# Nada fica rodando. Rode depois das outras partes, porque ele anota o que já está instalado.
set -u
[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }
AQUI="$(cd "$(dirname "$0")" && pwd)"
PARES="kit-sistema:/usr/local/sbin/kit-sistema:755
../chave:/etc/kit-notebook/chave:644
br.kit.sistema.policy:/usr/share/polkit-1/actions/br.kit.sistema.policy:644"

if [ "${1:-}" = "--desfazer" ]; then
  SAIU="/var/lib/kit-visual-removido/$(date +%Y%m%d-%H%M%S)"; mkdir -p "$SAIU"
  while IFS=: read -r _ destino _; do [ -e "$destino" ] && mv -f -- "$destino" "$SAIU/$(echo "$destino" | tr / _)"; done <<< "$PARES
:/var/lib/kit-notebook/sistema.json:"
  echo "Pronto. O botão continua atualizando o visual, mas não mexe mais no sistema."
  exit 0
fi

falta=""
for p in openssh-client pkexec python3; do dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q "ok installed" || falta="$falta $p"; done
[ -n "$falta" ] && { echo "Falta instalar:$falta"; echo "Rode: sudo apt install$falta"; exit 1; }
grep -q '^kit-notebook .*ssh-ed25519 ' "$AQUI/../chave" || { echo "Não achei a chave do kit. Não mudei nada."; exit 1; }
while IFS=: read -r origem destino modo; do
  install -D -o root -g root -m "$modo" "$AQUI/$origem" "$destino.novo" && mv -f -- "$destino.novo" "$destino" || { echo "Não consegui gravar $destino."; exit 1; }
done <<< "$PARES"
/usr/local/sbin/kit-sistema --anotar "$AQUI/.." || exit 1
echo "Pronto: as atualizações do sistema passam pela janela de senha."
