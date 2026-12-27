#!/bin/bash
# Instala o kit inteiro, na ordem certa. Rode sem sudo, num terminal aberto na conta de quem vai usar o computador:
#   bash instalar.sh              instala tudo
#   bash instalar.sh --so-visual  só a barra, a dock, o menu e as cores; não mexe no sistema
#   bash instalar.sh --desfazer   volta ao que era antes
# A senha é pedida pelo próprio sudo. Nada é apagado: o que sai vai para uma pasta de cópia.
set -u
KIT="$(cd "$(dirname "$0")" && pwd)/kit"
EU="$(id -un)"
FALHAS=""
parte(){ # nome, comando. As partes não dependem uma da outra: se uma não entrar, as outras continuam
  echo; echo "== $1"; shift; "$@"; }

case "${1:-}" in ""|--so-visual|--desfazer) ;; *) sed -n '2,6s/^# //p' "$0"; exit 1;; esac
[ "$(id -u)" != 0 ] || { echo "Rode sem sudo: bash instalar.sh"; exit 1; }
[ "${XDG_SESSION_TYPE:-x11}" != wayland ] && xfconf-query -c xfce4-panel -l >/dev/null 2>&1 ||
  { echo "Este kit é para o Linux Mint Xfce. Abra o terminal na área de trabalho dele e rode de novo. Nada foi mudado."; exit 1; }

if [ "${1:-}" = "--desfazer" ]; then
  # o botão Atualizações pode ter trazido uma versão mais nova que esta pasta: quem sabe desfazer é a que está em uso
  EM_USO="$HOME/.local/share/kit-visual"; N="$(sed -n 's/.*"numero": *\([0-9]*\).*/\1/p' "$EM_USO/versao.json" 2>/dev/null | head -n 1)"
  [ -z "$N" ] || [ ! -e "$EM_USO/versoes/$N/montar-visual.sh" ] || KIT="$EM_USO/versoes/$N"
  sudo -v || exit 1
  [ ! -d /usr/share/plymouth/themes/kit-abertura ] || parte "Tela de ligar" sudo bash "$KIT/abertura/instalar-abertura.sh" --desfazer
  [ ! -e /usr/local/sbin/kit-sistema ] || parte "Botão Atualizações" sudo bash "$KIT/atualizador/instalar-atualizador.sh" --desfazer
  [ ! -e /var/lib/kit-seguranca/estado ] || parte "Segurança" sudo bash "$KIT/seguranca/instalar-seguranca.sh" --desfazer "$EU"
  [ ! -e /usr/local/sbin/kit-tela-antiga ] || parte "Tela de senha" sudo bash "$KIT/tela-de-bloqueio/instalar-bloqueio.sh" --desfazer "$EU"
  [ ! -e /usr/local/sbin/modo-cpu ] || parte "Desempenho" sudo bash "$KIT/desempenho/instalar-desempenho.sh" --desfazer
  parte "Visual" bash "$KIT/montar-visual.sh" --desfazer || exit 1
  echo; echo "Reinicie o computador para terminar."
  exit 0
fi

if ! grep -qsE '^(UBUNTU_CODENAME|VERSION_CODENAME)=resolute$' /etc/os-release; then
  echo "O kit foi feito e testado no Linux Mint 27 Xfce. O seu sistema é: $(. /etc/os-release; echo "$PRETTY_NAME")."
  read -r -p "Pode não funcionar. Quer tentar mesmo assim? (s/N) " R; case "$R" in s|S|sim|Sim) ;; *) echo "Nada foi mudado."; exit 1;; esac
fi

PACOTES="xfce4-docklike-plugin xfce4-whiskermenu-plugin xfce4-pulseaudio-plugin xfce4-power-manager-plugins xfce4-screenshooter
  xfce4-taskmanager xfce4-notifyd xsct pulseaudio-utils python3-gi gir1.2-gtk-3.0 librsvg2-common openssh-client"
[ "${1:-}" = "--so-visual" ] || PACOTES="$PACOTES pkexec python3 lightdm lightdm-gtk-greeter light-locker ufw"
FALTA=""
for p in $PACOTES; do dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q "ok installed" || FALTA="$FALTA $p"; done
if [ -n "$FALTA" ]; then
  echo "Vou instalar da loja do Mint:$FALTA"
  sudo apt-get update; sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y $FALTA ||
    { echo "Não consegui instalar os programas que faltam. Veja se há internet e rode de novo."; exit 1; }
fi

if [ "${1:-}" != "--so-visual" ]; then
  sudo -v || exit 1
  parte "1 de 5: desempenho" sudo bash "$KIT/desempenho/instalar-desempenho.sh" "$EU" || FALHAS="$FALHAS, desempenho"
  parte "2 de 5: visual" bash "$KIT/montar-visual.sh" || { echo "O visual não entrou. Parei aqui. Para voltar: bash instalar.sh --desfazer"; exit 1; }
  parte "3 de 5: tela de senha" sudo bash "$KIT/tela-de-bloqueio/instalar-bloqueio.sh" "$EU" || FALHAS="$FALHAS, tela de senha"
  parte "4 de 5: segurança" sudo bash "$KIT/seguranca/instalar-seguranca.sh" "$EU" || { [ $? = 2 ] || FALHAS="$FALHAS, segurança"; } # 2 = entrou, com aviso
  parte "5 de 5: botão Atualizações" sudo bash "$KIT/atualizador/instalar-atualizador.sh" "$EU" || FALHAS="$FALHAS, botão Atualizações"
else
  parte "Visual" bash "$KIT/montar-visual.sh" || exit 1
fi

echo
[ -z "$FALHAS" ] || { echo "Entrou, menos: ${FALHAS#, }. O motivo está escrito acima. Depois de resolver, é só rodar de novo."; exit 1; }
echo "Pronto! Guarde esta pasta: ela serve para desfazer. Agora reinicie o computador."
