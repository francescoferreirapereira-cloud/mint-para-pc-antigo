#!/bin/bash
# Muda ajustes que já existiam. Recebe o número da versão que estava montada. Pode rodar mais de uma vez.
# Ajuste apagado aqui volta logo em seguida com o valor novo, pelo posicao.py --atualizar.
if [ "$1" -lt 4 ]; then
  for par in restart:reboot shutdown:halt; do # reiniciar e desligar do menu, só se ainda eram os do kit
    chave="/plugins/plugin-1/command-${par%:*}"
    [ "$(xfconf-query -c xfce4-panel -p "$chave" 2>/dev/null)" = "xfce4-session-logout --${par#*:}" ] && xfconf-query -c xfce4-panel -p "$chave" -r
  done
  xfconf-query -c keyboards -p /Default/Numlock -n -t bool -s true # teclado numérico já ligado ao entrar
fi
if [ "$1" -lt 5 ]; then
  # miniatura da dock: era pequena demais para a moldura. Só muda se ainda era a do kit
  sed -i 's/^previewScale=0\.2$/previewScale=0.3/' "$HOME/.config/xfce4/panel/docklike-20.rc" 2>/dev/null
  # consertos feitos à mão antes desta versão, que agora moram no kit
  sed -i '/miniatura-certinha: /,/fim miniatura-certinha/d' "$HOME/.config/gtk-3.0/gtk.css" 2>/dev/null
  FORA="$HOME/.local/share/kit-visual/removido-na-versao-5"
  for a in "$HOME/.config/autostart/central-ao-passar.desktop" "$HOME/.local/bin/central-ao-passar"; do
    [ -e "$a" ] && mkdir -p "$FORA" && mv -f -- "$a" "$FORA/"; done
  pkill -u "$(id -u)" -f '/\.local/bin/central-ao-passar'
  xfconf-query -c xfwm4 -p /general/wrap_windows -n -t bool -s false # arrastar a janela até a beirada encaixa ela na metade
fi
if [ "$1" -lt 6 ]; then
  K="$HOME/.local/share/kit-visual"; PRINT="/usr/bin/python3 -I $K/tirar-print.py"
  # a tecla Windows agora é do ao-passar.py: nos atalhos do Xfce ela segurava o teclado, e Windows + seta não funcionava
  chave=/commands/custom/Super_L
  [ "$(xfconf-query -c xfce4-keyboard-shortcuts -p "$chave" 2>/dev/null)" = "xfce4-popup-whiskermenu" ] && xfconf-query -c xfce4-keyboard-shortcuts -p "$chave" -r
  tecla(){ # tecla, comando novo, comandos de fábrica do Mint ou do kit. Se for outro, foi ela que escolheu: fica
    local onde="/commands/custom/$1" novo="$2" tem v; tem="$(xfconf-query -c xfce4-keyboard-shortcuts -p "$onde" 2>/dev/null)"; shift 2
    for v; do [ "$tem" = "$v" ] && xfconf-query -c xfce4-keyboard-shortcuts -p "$onde" -s "$novo"; done; }
  tecla "<Super>i" "/usr/bin/python3 -I $K/ligeiro.py $K/configuracoes.py" xfce4-settings-manager # a janela nova
  tecla Print "$PRINT -f" xfce4-screenshooter # eram duas janelas até guardar. Agora copia, guarda e avisa
  tecla "<Alt>Print" "$PRINT -w" "xfce4-screenshooter -w"; tecla "<Shift>Print" "$PRINT -r" "xfce4-screenshooter -r"
  tecla "<Shift><Super>s" "$PRINT -r" "xfce4-screenshooter -r -c" "xfce4-screenshooter -r"
  # teclado numérico: um toque sem querer no Num Lock antes de desligar deixava os números desligados na vez seguinte
  [ "$(xfconf-query -c keyboards -p /Default/RestoreNumlock 2>/dev/null)" = true ] && xfconf-query -c keyboards -p /Default/RestoreNumlock -s false
  # menu: nomes das categorias à esquerda, e sem o Suspender, que se confundia com a Luz noturna. Só o que ainda era do kit
  for par in show-command-suspend:true position-categories-horizontal:true position-categories-alternate:false category-show-name:false menu-width:600; do
    chave="/plugins/plugin-1/${par%:*}"
    [ "$(xfconf-query -c xfce4-panel -p "$chave" 2>/dev/null)" = "${par#*:}" ] && xfconf-query -c xfce4-panel -p "$chave" -r
  done
fi
if [ "$1" -lt 7 ]; then
  K="$HOME/.local/share/kit-visual"; VELHO="/usr/bin/python3 $K/configuracoes.py"; NOVO="/usr/bin/python3 -I $K/ligeiro.py $K/configuracoes.py"
  # a janela de Configurações abre com o Python já traduzido. Só muda se o comando ainda era o do kit
  chave="/commands/custom/<Super>i"
  [ "$(xfconf-query -c xfce4-keyboard-shortcuts -p "$chave" 2>/dev/null)" = "$VELHO" ] && xfconf-query -c xfce4-keyboard-shortcuts -p "$chave" -s "$NOVO"
  chave=/plugins/plugin-1/command-settings
  [ "$(xfconf-query -c xfce4-panel -p "$chave" 2>/dev/null)" = "$VELHO" ] && xfconf-query -c xfce4-panel -p "$chave" -r
  for tecla in "<Primary><Alt>Delete" "<Primary><Shift>Escape"; do # abriam o Gerenciador de tarefas, técnico demais. Agora é uma lista com o botão Fechar
    chave="/commands/custom/$tecla"
    [ "$(xfconf-query -c xfce4-keyboard-shortcuts -p "$chave" 2>/dev/null)" = "xfce4-taskmanager" ] &&
      xfconf-query -c xfce4-keyboard-shortcuts -p "$chave" -s "$NOVO \"Fechar programa travado\""; done
  # o compositor continua ligado: só deixa de abrir o 3D inteiro para escolher o modo que já usa em placa Intel. Vale ao entrar de novo
  if grep -qs '^0x8086$' /sys/class/drm/card*/device/vendor && [ "$(xfconf-query -c xfwm4 -p /general/vblank_mode 2>/dev/null)" = auto ]; then
    xfconf-query -c xfwm4 -p /general/vblank_mode -s xpresent; fi
fi
if [ "$1" -lt 8 ]; then
  B=/plugins/plugin-1
  # o que o menu oferece quando não acha programa: entra "Procurar nos meus arquivos". Só se ainda era o do kit
  [ "$(xfconf-query -c xfce4-panel -p $B/search-actions 2>/dev/null)" = 2 ] && [ "$(xfconf-query -c xfce4-panel -p $B/search-actions/action-1/name 2>/dev/null)" = "Procurar no YouTube" ] &&
    xfconf-query -c xfce4-panel -p $B/search-actions -r -R
  # e "Procurar arquivos" entra no fim dos fixados, sem mexer nos da pessoa
  mapfile -t F < <(xfconf-query -c xfce4-panel -p $B/favorites 2>/dev/null | sed 1,2d)
  if [ "${#F[@]}" -gt 0 ] && ! printf '%s\n' "${F[@]}" | grep -qx kit-procurar.desktop; then
    todos=(); for f in "${F[@]}" kit-procurar.desktop; do todos+=(-t string -s "$f"); done
    xfconf-query -c xfce4-panel -p $B/favorites -a "${todos[@]}"; fi
  # o menu ficou mais largo, para caberem todos os fixados, e cresce com as letras. Se a pessoa já puxou a beirada dele, fica o dela
  largo="$(xfconf-query -c xfce4-panel -p $B/menu-width 2>/dev/null)"
  if [ -z "$largo" ] || [ "$largo" = 680 ]; then for lado in width height; do xfconf-query -c xfce4-panel -p $B/menu-$lado -r 2>/dev/null; done; fi
fi
exit 0
