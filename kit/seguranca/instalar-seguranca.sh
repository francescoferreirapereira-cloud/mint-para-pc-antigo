#!/bin/bash
# Segurança leve: firewall, correções que entram sozinhas, navegador protegido e pendrive que não abre programa.
#   sudo ./instalar-seguranca.sh NOME_DO_USUARIO
#   sudo ./instalar-seguranca.sh --desfazer NOME_DO_USUARIO
# Rode com a sessão da pessoa aberta. O nome só serve para conferir o pendrive e o navegador da pessoa.
# Nada fica rodando a mais. O que havia antes fica guardado em /var/lib/kit-seguranca.
#
# Conferência completa, de vez em quando (relatório em inglês, para quem entende):
#   sudo apt install lynis && sudo systemctl disable --now lynis.timer && sudo lynis audit system --quick
# O segundo comando é preciso: o pacote vem com uma conferência diária ligada, pesada para este notebook.
set -u
[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }
export LC_ALL=C
AQUI="$(cd "$(dirname "$0")" && pwd)"
ANTES=/var/lib/kit-seguranca
SAIU="/var/lib/kit-visual-removido/$(date +%Y%m%d-%H%M%S)"
POLITICA=/etc/firefox/policies/policies.json
OPCOES=/etc/mintupdate-automatic-upgrades.conf       # opções da atualização automática do Mint
LIGADA=/var/lib/linuxmint/mintupdate-automatic-upgrades-enabled
AVISOS=0
aviso(){ echo "AVISO: $*"; AVISOS=$((AVISOS + 1)); }
tem(){ command -v "$1" >/dev/null 2>&1; }
copia(){ echo "$ANTES/$(echo "$1" | tr / _)"; }
tirar(){ [ -e "$1" ] || return 0; mkdir -p "$SAIU" && mv -f -- "$1" "$SAIU/$(echo "$1" | tr / _)"; }
# guarda só a primeira vez; se o arquivo não existia, anota isso
guardar(){
  local c; c="$(copia "$1")"
  { [ -e "$c" ] || [ -e "$c.nao-existia" ]; } && return 0
  if [ -e "$1" ]; then cp -a -- "$1" "$c.novo" && mv -f -- "$c.novo" "$c" && echo "Já existia $1. Guardei em $c."
  else : > "$c.nao-existia"; fi
}
voltar(){
  local c; c="$(copia "$1")"
  if [ -e "$c" ]; then tirar "$1"; cp -a -- "$c" "$1"; elif [ -e "$c.nao-existia" ]; then tirar "$1"; fi
}
DESFAZER=0; [ "${1:-}" = "--desfazer" ] && { DESFAZER=1; shift; }
QUEM="${1:-${SUDO_USER:-}}"; [ "$QUEM" = root ] && QUEM=""
[ -z "$QUEM" ] || id "$QUEM" >/dev/null 2>&1 || { echo "Não existe a pessoa $QUEM. Uso: sudo $0 [--desfazer] NOME_DO_USUARIO"; exit 1; }
como(){ runuser -u "$QUEM" -- env HOME="$(getent passwd "$QUEM" | cut -d: -f6)" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u "$QUEM")/bus" "$@"; }

if [ "$DESFAZER" = 1 ]; then
  [ -e "$ANTES/estado" ] || { echo "Não achei o que foi guardado na instalação. Não mudei nada."; exit 1; }
  firewall=; entrada=; atualiza=; ssh=; pendrive=
  . "$ANTES/estado"
  voltar "$POLITICA"
  [ "$atualiza" = nao ] && [ -e "$LIGADA" ] && tem mintupdate-automation && mintupdate-automation upgrade disable >/dev/null 2>&1
  voltar "$OPCOES"
  if tem ufw; then
    [ "$ssh" = sim ] && ufw delete limit 22/tcp >/dev/null
    [ "$entrada" = ACCEPT ] && ufw default allow incoming >/dev/null
    [ "$firewall" = nao ] && ufw disable >/dev/null
  fi
  for p in $pendrive; do [ -n "$QUEM" ] && como xfconf-query -c thunar-volman -p "$p" -s true; done
  tirar "$ANTES"
  echo "Pronto: voltou ao que era antes. O que saiu está em $SAIU."
  exit 0
fi

python3 -I -m json.tool "$AQUI/policies.json" >/dev/null || { echo "policies.json com erro. Parei, sem mudar nada."; exit 1; }
tem ufw || apt-get install -y ufw >/dev/null 2>&1 || aviso "não consegui instalar o ufw (firewall)."
mkdir -p "$ANTES" || exit 1
if [ ! -e "$ANTES/estado" ]; then
  {
    echo "firewall=$(grep -qs '^ENABLED=yes' /etc/ufw/ufw.conf && echo sim || echo nao)"
    echo "entrada=$(sed -n 's/^DEFAULT_INPUT_POLICY="\([A-Z]*\)"$/\1/p' /etc/default/ufw 2>/dev/null)"
    echo "atualiza=$([ -e "$LIGADA" ] && echo sim || echo nao)"
  } > "$ANTES/estado.novo" && mv -f -- "$ANTES/estado.novo" "$ANTES/estado" || exit 1
fi

# 1. navegador. O DNS da Cloudflare responde 0.0.0.0 para site perigoso, e o Firefox só aceita essa resposta com
#    network.trr.allow-rfc1918 ligado: sem ele, pergunta de novo ao DNS comum e o site abre (testado no Firefox 162).
if guardar "$POLITICA" && install -D -o root -g root -m 644 "$AQUI/policies.json" "$POLITICA"; then
  echo "Navegador: a proteção entra na próxima vez que o Firefox abrir com internet."
else aviso "não consegui colocar as regras do Firefox."; fi

# 2. firewall: ninguém de fora entra, tudo de dentro sai
if tem ufw; then
  if systemctl is-active --quiet ssh.socket || systemctl is-active --quiet ssh.service; then
    # não corta quem está ajudando de longe, mas freia quem tenta adivinhar a senha
    if ! ufw show added | grep -qw 22; then ufw limit 22/tcp >/dev/null && echo "ssh=sim" >> "$ANTES/estado"; fi
    aviso "o acesso de longe (SSH) está ligado e deixei essa porta aberta. Quando não precisar mais: sudo systemctl disable --now ssh.socket ssh.service"
  fi
  grep -q '^DEFAULT_INPUT_POLICY="ACCEPT"' /etc/default/ufw && ufw default deny incoming >/dev/null
  ufw --force enable >/dev/null 2>&1
  if ufw status | grep -q '^Status: active'; then echo "Firewall: ligado."; else aviso "o firewall não ligou. Veja o motivo com: sudo ufw enable"; fi
fi

# 3. atualização: a automação do próprio Mint, só com as correções de segurança (o Firefox conta como uma)
if tem mintupdate-automation; then
  guardar "$OPCOES"
  grep -qsx -- '--only-security' "$OPCOES" || printf '\n# kit-visual: instala sozinho só as correções de segurança\n--only-security\n' >> "$OPCOES"
  [ -e "$LIGADA" ] || mintupdate-automation upgrade enable </dev/null >/dev/null 2>&1
  if [ -e "$LIGADA" ] && systemctl is-enabled --quiet mintupdate-automation-upgrade.timer 2>/dev/null; then
    echo "Atualizações: as de segurança entram sozinhas uma vez por dia, na tomada ou com a bateria acima de 75%."
  else aviso "a atualização automática não ligou. Ligue em Gerenciador de Atualizações > Editar > Preferências > Automação."; fi
else aviso "não achei o Gerenciador de Atualizações do Mint. Não mudei as atualizações."; fi

# 4. pendrive: no Xfce já vem assim; só desliga se alguém ligou
if [ -n "$QUEM" ]; then
  for p in /autorun/enabled /autoopen/enabled; do
    [ "$(como xfconf-query -c thunar-volman -p "$p" 2>/dev/null)" = true ] || continue
    como xfconf-query -c thunar-volman -p "$p" -s false && echo "pendrive=\"\${pendrive:-} $p\"" >> "$ANTES/estado" && echo "Pendrive: desliguei o abrir sozinho."
  done
fi

echo; echo "Como ficou:"
# pela entrada, e não pelo caminho: ela pode não ter acesso à pasta de quem baixou o kit
if [ -n "$QUEM" ]; then como python3 -I - < "$AQUI/../seguranca.py"; else python3 -I - < "$AQUI/../seguranca.py"; fi
[ "$AVISOS" = 0 ] || { echo; echo "A instalação terminou com $AVISOS aviso(s). Leia acima."; exit 2; }
