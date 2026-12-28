#!/bin/bash
# Monta a barra, a dock e a central rápida no Xfce, igual às fotos da pasta fotos.
# Só mexe na pasta da pessoa, não usa sudo e nunca apaga nada: o que sai vai para uma pasta de cópia.
#   ./montar-visual.sh             monta
#   ./montar-visual.sh --desfazer  volta ao que era antes da primeira montagem
#   ./montar-visual.sh --atualizar NUMERO  usado pelo atualizar.py: troca só os arquivos e respeita o que a pessoa mudou.
#                                          NUMERO é a versão que estava montada
set -u
: "${HOME:?}"
AQUI="$(cd "$(dirname "$0")" && pwd)"
PASTA="$HOME/.local/share/kit-visual"
COPIA="$PASTA/copia-antes"
APPS="$HOME/.local/share/applications"
ICONES="$HOME/.local/share/icons/hicolor/scalable/actions"
SERVICOS="$HOME/.local/share/dbus-1/services"
INICIO="$HOME/.config/autostart"
GTK="$HOME/.config/gtk-3.0"
ID=br.kit.CentralRapida
AJUSTES="$HOME/.config/kit-visual.json"
EU="$(id -un)"
ligar_painel(){ trap - HUP INT TERM; setsid -f xfce4-panel >/dev/null 2>&1 </dev/null; sleep 2; }
parar_painel(){ # pelo D-Bus, porque "xfce4-panel --quit" abre uma janela de erro e fica esperando se a barra não estiver pronta
  local sm; sm="$(tr '\0' '\n' 2>/dev/null < "/proc/$(pgrep -u "$EU" -x xfce4-panel | head -n 1)/environ" | sed -n 's/^SESSION_MANAGER=//p')"
  [ -n "$sm" ] && export SESSION_MANAGER="$sm" # a próxima barra entra na sessão da pessoa mesmo se isto rodar por fora
  gdbus call --session --timeout 8 --dest org.xfce.Panel --object-path /org/xfce/Panel --method org.xfce.Panel.Terminate false >/dev/null 2>&1
  for _ in $(seq 1 16); do pgrep -u "$EU" -x xfce4-panel >/dev/null || return 0; sleep .5; done
  pkill -u "$EU" -x xfce4-panel; sleep 1; }
guardar(){ # move um arquivo para a pasta de removidos, se existir
  [ -e "$1" ] && mkdir -p "$SAIU" && mv -f -- "$1" "$SAIU/"; return 0; }
botao_direito(){ # põe "Trocar o papel de parede" no botão direito da área de trabalho; com "tirar", tira. Vale ao entrar de novo
  local mesa; mesa="$(xdg-user-dir DESKTOP 2>/dev/null)"; [ "${mesa:-$HOME}" != "$HOME" ] || return 0
  python3 -I - "$HOME/.config/Thunar/uca.xml" "${mesa##*/}" "/usr/bin/python3 -I $PASTA/ligeiro.py $PASTA/configuracoes.py Personalização" "${1:-por}" <<'P'
import os
import sys
import xml.etree.ElementTree as xml

dela, mesa, comando, pedido = sys.argv[1:]
try:
    arvore = xml.parse(dela if os.path.exists(dela) else "/etc/xdg/Thunar/uca.xml")
except (OSError, xml.ParseError):
    if os.path.exists(dela):
        sys.exit()
    arvore = xml.ElementTree(xml.Element("actions"))
acoes = arvore.getroot()
nossa = [acao for acao in acoes if acao.findtext("unique-id") == "kit-papel-de-parede"]
if bool(nossa) == (pedido == "por"):
    sys.exit()
for acao in nossa:
    acoes.remove(acao)
if not nossa:
    acao = xml.SubElement(acoes, "action")
    for nome, texto in (("icon", "preferences-desktop-wallpaper"), ("name", "Trocar o papel de parede"), ("unique-id", "kit-papel-de-parede"),
                        ("command", comando), ("description", ""), ("patterns", mesa), ("directories", None)):
        xml.SubElement(acao, nome).text = texto
os.makedirs(os.path.dirname(dela), exist_ok=True)
arvore.write(dela + ".novo", encoding="UTF-8", xml_declaration=True)
os.replace(dela + ".novo", dela)
P
}

[ "${XDG_SESSION_TYPE:-x11}" = "wayland" ] && { echo "A miniatura da dock só funciona na sessão X11 (Xorg)."; exit 1; }
xfconf-query -c xfce4-panel -l >/dev/null 2>&1 || { echo "Rode num terminal aberto dentro da sessão da pessoa, sem sudo. Nada foi mudado."; exit 1; }

if [ "${1:-}" = "--desfazer" ]; then
  [ -e /etc/lightdm/lightdm-gtk-greeter.conf.d/90-kit-visual.conf ] && {
    echo "Desfaça primeiro a tela de bloqueio (e a de ligar, se estiver em uso: sudo $AQUI/abertura/instalar-abertura.sh --desfazer): sudo $AQUI/tela-de-bloqueio/instalar-bloqueio.sh --desfazer $EU"; exit 1; }
  [ -d "$COPIA/xfce4" ] || { echo "Não achei a cópia de antes. Nada foi mudado."; exit 1; }
  SAIU="$PASTA/removido-$(date +%Y%m%d-%H%M%S)"; VOLTA="$HOME/.config/xfce4-voltando-$$"; mkdir -p "$SAIU"
  cp -a "$COPIA/xfce4" "$VOLTA" || { echo "Não consegui trazer a cópia de volta. Nada foi mudado; ela continua em $COPIA."; exit 1; }
  trap '' HUP INT TERM # são poucos segundos: fechar o terminal agora deixaria tudo pela metade
  parar_painel; pkill -u "$EU" -x xfconfd; sleep 1
  mv -- "$HOME/.config/xfce4" "$SAIU/xfce4" && mv -T -- "$VOLTA" "$HOME/.config/xfce4"; pkill -u "$EU" -x xfconfd
  guardar "$GTK/gtk.css"; [ -f "$COPIA/gtk.css" ] && cp -a "$COPIA/gtk.css" "$GTK/gtk.css"
  guardar "$SERVICOS/$ID.service"; guardar "$AJUSTES"
  for a in kit-conferir kit-ao-passar kit-apagar-tela; do guardar "$INICIO/$a.desktop"; done # o último é a janela de Configurações que cria
  botao_direito tirar
  grep -qs "^X-Kit-Visual=" "$INICIO/blueman.desktop" && guardar "$INICIO/blueman.desktop"
  python3 -I "$PASTA/escritorio.py" --desfazer || echo "O LibreOffice está aberto: os ajustes dele ficaram como estão."
  pkill -u "$EU" -f "$PASTA/(ao-passar|atualizar).py" # o segundo é o que espera dois minutos para procurar versão nova
  for a in "$APPS/$ID" "$APPS"/kit-{powerpoint-online,word-online,youtube-site,lixeira,fotos,procurar} "$APPS"/kit-ajuste-{som,tela,rede,cores,conta,atualizar} "$APPS/kit-programa-do-windows"; do guardar "$a.desktop"; done
  for a in "$AQUI"/icones/menu/*.svg; do guardar "$ICONES/${a##*/}"; done
  for a in firefox thunar mintinstall xfce-settings-manager xfce4-screenshooter libreoffice-{writer,calc,impress} org.x.editor xed org.xfce.mousepad; do # só os que o kit criou
    grep -qs "^X-Kit-Visual=" "$APPS/$a.desktop" && guardar "$APPS/$a.desktop"; done
  command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null
  for a in "$HOME"/.themes/Kit-*; do guardar "$a"; done
  [ -d "$COPIA/autostart" ] && cp -a "$COPIA/autostart/." "$INICIO/"
  mv -- "$COPIA" "$SAIU/copia-antes" # se montar outra vez, guarda uma cópia nova
  ligar_painel; pgrep -u "$EU" -x xfdesktop >/dev/null && xfdesktop --reload
  echo "Pronto, voltou ao que era. Saia da sessão e entre de novo para conferir."
  exit 0
fi

ATUALIZAR=""; [ "${1:-}" = "--atualizar" ] && ATUALIZAR="${2:-0}"
[ -n "$ATUALIZAR" ] && [ ! -d "$COPIA" ] && { echo "O kit não está montado nesta conta."; exit 1; }
LIVRE="$(df -Pm "$HOME" | awk 'NR == 2 {print $4}')" # acabar o espaço no meio misturaria as duas versões
[ "${LIVRE:-999}" -lt 50 ] && { echo "O HD está cheio. Libere espaço e tente de novo. Nada foi mudado."; exit 1; }

# ---------- 1. conferir ----------
falta=""
for p in xfce4-docklike-plugin xfce4-whiskermenu-plugin xfce4-pulseaudio-plugin xfce4-power-manager-plugins \
         xfce4-screenshooter xfce4-taskmanager xfce4-notifyd xsct pulseaudio-utils python3-gi gir1.2-gtk-3.0 librsvg2-common; do
  dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q "ok installed" || falta="$falta $p"
done
[ -n "$falta" ] && { echo "Falta instalar:$falta"; echo "Rode: sudo apt install$falta"; exit 1; }

# ---------- 2. cópia de segurança (só na primeira vez) ----------
mkdir -p "$PASTA" "$APPS" "$GTK" "$INICIO" "$SERVICOS"
mapfile -t DOCKS < <(grep -lsE '^Exec=(.*/)?plank( |$)' "$INICIO"/*.desktop) # a dock antiga pode ter sido criada com outro nome
if [ ! -d "$COPIA" ]; then # só ganha o nome final quando tudo foi copiado
  sleep 6 # o Xfce leva até 5 segundos para gravar no disco um ajuste que acabou de mudar
  T="$PASTA/copia-incompleta-$(date +%Y%m%d-%H%M%S)"; mkdir -p "$T"
  cp -a "$HOME/.config/xfce4" "$T/xfce4" &&
  { [ ! -e "$GTK/gtk.css" ] || cp -a "$GTK/gtk.css" "$T/gtk.css"; } &&
  { [ ${#DOCKS[@]} -eq 0 ] || { mkdir "$T/autostart" && cp -a -- "${DOCKS[@]}" "$T/autostart/"; }; } &&
  mv -T -- "$T" "$COPIA" || { echo "Não consegui guardar a cópia. Parei aqui, sem mudar nada."; exit 1; }
fi

# ---------- 3. arquivos do kit ----------
N="$(sed -n 's/.*"numero": *\([0-9]*\).*/\1/p' "$AQUI/versao.json" 2>/dev/null | head -n 1)"; N="${N:-1}"
if [ "$AQUI" != "$PASTA/versoes/$N" ]; then # guarda esta versão inteira, para o botão de voltar
  mkdir -p "$PASTA/versoes"; T="$(mktemp -d "$PASTA/versoes/.guardando-XXXXXX")"; chmod 755 "$T"
  tar -C "$AQUI" --exclude=./fotos --exclude=./PROMPT.txt --exclude=__pycache__ -cf - . | tar -C "$T" -xf - || { echo "Não consegui guardar a versão. Parei aqui."; exit 1; }
  [ -e "$PASTA/versoes/$N" ] && mv -T -- "$PASTA/versoes/$N" "$PASTA/versoes/.velha-$N-$(date +%Y%m%d-%H%M%S)"
  mv -T -- "$T" "$PASTA/versoes/$N"; fi
for a in icones ligeiro.py janelas.py procurar.py central-rapida.py configuracoes.py posicao.py tema.py seguranca.py atualizar.py abertura.py ao-passar.py abrir-site.py tirar-print.py escritorio.py programa-do-windows.py chave; do # troca inteiro de uma vez: falta de luz não deixa arquivo pela metade
  [ -d "$AQUI/$a" ] && { cp -r "$AQUI/$a" "$PASTA/"; continue; }
  [ -e "$AQUI/$a" ] && cp "$AQUI/$a" "$PASTA/$a.novo" && mv -f -- "$PASTA/$a.novo" "$PASTA/$a"; done
mkdir -p "$ICONES"; cp "$AQUI"/icones/menu/*.svg "$ICONES/" # os desenhos do rodapé do menu
[ -e "$PASTA/bandeja.svg" ] && mv -f -- "$PASTA/bandeja.svg" "$PASTA/icones/" # até a versão 5 morava ao lado do papel de parede, e a janela de trocar o fundo oferecia ele
[ -z "$ATUALIZAR" ] && [ -e "$AQUI/versao.json" ] && cp "$AQUI/versao.json" "$PASTA/versao.json"
chmod +x "$PASTA/central-rapida.py"
por(){ # canal, propriedade, tipo, valor. Numa atualização não passa por cima do que a pessoa mudou
  [ -n "$ATUALIZAR" ] && xfconf-query -c "$1" -p "$2" >/dev/null 2>&1 && return 0
  xfconf-query -c "$1" -p "$2" -n -t "$3" -s "$4"; }
cat > "$SERVICOS/$ID.service" <<X
[D-BUS Service]
Name=$ID
Exec=/usr/bin/python3 -I "$PASTA/ligeiro.py" "$PASTA/central-rapida.py" --gapplication-service
X
# LibreOffice sem telas de boas-vindas e salvando no formato do Word. Com ele aberto não dá: fica para a próxima vez que ela entrar
FALTA="$PASTA/falta-escritorio"
if python3 -I "$PASTA/escritorio.py"; then [ ! -e "$FALTA" ] || mv -f -- "$FALTA" "$FALTA-feito"; else : > "$FALTA"; fi
# toda vez que a pessoa liga e entra, procura se há versão nova e avisa. Espera dois minutos para não pesar na hora de ligar;
# sem internet, tenta mais duas vezes e desiste
cat > "$INICIO/kit-conferir.desktop" <<X
[Desktop Entry]
Type=Application
Name=Procurar versão nova do kit
NoDisplay=true
Exec=sh -c "sleep 120; test ! -e $FALTA || ! nice python3 -I $PASTA/escritorio.py || mv $FALTA $FALTA-feito; exec nice python3 $PASTA/atualizar.py --conferir --agora --avisar --insistir"
X
cat > "$INICIO/kit-ao-passar.desktop" <<X
[Desktop Entry]
Type=Application
Name=Abrir a central com o mouse
NoDisplay=true
Exec=/usr/bin/python3 -I $PASTA/ao-passar.py
X
# o ícone do Bluetooth abre 40 segundos depois de entrar, para não disputar o HD com a área de trabalho. O Bluetooth liga igual.
# Se já existe um arquivo da pessoa (que desligou nas Configurações, por exemplo), fica o dela
AZUL=/etc/xdg/autostart/blueman.desktop
[ ! -f $AZUL ] || [ -e "$INICIO/blueman.desktop" ] || { sed -e 's|^Exec=.*|Exec=sh -c "sleep 40; exec blueman-applet"|' -e '/^\[Desktop Entry\]/a X-Kit-Visual=1' $AZUL > "$PASTA/blueman.novo" &&
  mv -f -- "$PASTA/blueman.novo" "$INICIO/blueman.desktop"; }
botao_direito
icone(){ # desenho do kit, ícones do próprio aplicativo que o Mint já traz (o primeiro que existir, no tamanho grande)
  local n d
  for n in ${2:-}; do for d in Mint-Y/apps/48@2x hicolor/128x128/apps hicolor/256x256/apps Mint-Y/apps/48; do
    [ -e "/usr/share/icons/$d/$n.png" ] && { echo "/usr/share/icons/$d/$n.png"; return; }; done; done
  echo "$PASTA/icones/$1.svg"; }
atalho(){ # arquivo, nome, comando, ícone, categorias, palavras para a busca do menu, mostra o mouse ocupado enquanto abre
cat > "$APPS/$1.desktop" <<X
[Desktop Entry]
Type=Application
Name=$2
Exec=$3
Icon=$4
Terminal=false
Categories=$5;
Keywords=${6:-};
StartupNotify=${7:-false}
X
}
atalho "$ID" "Central rápida" "gapplication launch $ID" "$(icone central)" "Settings"
SITE="/usr/bin/python3 -I $PASTA/ligeiro.py $PASTA/abrir-site.py" # vai para a aba que já está aberta, ou abre uma nova na mesma janela
atalho kit-powerpoint-online "PowerPoint na internet" "$SITE powerpoint" "$(icone apresentacoes ms-powerpoint)" "Office;Education" "slides;apresentação;trabalho" true
atalho kit-word-online "Word na internet" "$SITE word" "$(icone textos ms-word)" "Office;Education" "texto;documento;redação;trabalho" true
atalho kit-youtube-site "YouTube" "$SITE youtube" "$(icone videos 'web-google-youtube YouTube-youtube.com youtube')" "Network;Education" "vídeo;música;aula" true
LIXEIRA=user-trash; [ -d /usr/share/icons/Mint-Y/places ] || LIXEIRA="$(icone lixeira)" # pelo nome, acompanha a cor que a pessoa escolher
atalho kit-lixeira "Lixeira" "exo-open trash:///" "$LIXEIRA" "Utility"
# mesmos programas do Mint, com nome mais simples e as palavras que a pessoa pode procurar no menu
simples(){ # programa, nome, ícone (ou -), palavras, outro comando no lugar do dele
  local de="/usr/share/applications/$1.desktop" para="$APPS/$1.desktop"
  if [ -f "$de" ] && { [ ! -f "$para" ] || grep -qs "^X-Kit-Visual=" "$para"; }; then
    awk -v nome="$2" -v icone="$3" -v palavras="$4" -v comando="${5:-}" '
      /^\[/ { principal = ($0 == "[Desktop Entry]"); print
              if (principal) { print "Name=" nome; print "Keywords=" palavras ";"; if (comando) print "Exec=" comando; print "X-Kit-Visual=1" } next }
      principal && /^(Name|Keywords)(\[|=)/ { next }
      principal && comando && /^(Exec|TryExec|Comment|GenericName)(\[|=)/ { next }
      principal && icone != "-" && /^Icon=/ { print "Icon=" icone; next }
      nome ~ /Writer/ && /^MimeType=/ { gsub("text/plain;", "") } # aqui ele passaria na frente do editor de texto
      { print }' "$de" > "$para"; fi; }
simples firefox "Firefox" "$(icone navegador 'firefox org.mozilla.firefox')" "internet;navegador;site;google;chrome;web"
simples thunar "Arquivos" - "pastas;documentos;downloads;explorador de arquivos;meu computador;pen drive"
simples libreoffice-writer "LibreOffice Writer" - "word;escrever;texto;trabalho;redação;documento;escola;carta;currículo;docx"
simples libreoffice-calc "LibreOffice Calc" - "excel;planilha;tabela;conta;gráfico;xlsx"
simples libreoffice-impress "LibreOffice Impress" - "powerpoint;slides;apresentação;trabalho;pptx"
for a in org.x.editor xed org.xfce.mousepad; do simples $a "Editor de texto" - "bloco de notas;notepad;anotações;lembrete;txt"; done
IMAGENS="$(xdg-user-dir PICTURES 2>/dev/null)"
[ -d "$IMAGENS" ] && atalho kit-fotos "Fotos" "thunar \"$IMAGENS\"" folder-pictures Graphics "imagens;galeria;prints;figuras" true
atalho kit-procurar "Procurar arquivos" "/usr/bin/python3 -I $PASTA/ligeiro.py $PASTA/procurar.py" "$(icone procurar)" Utility "achar;buscar;busca;perdi;sumiu;arquivo;documento;foto;trabalho;música" true
simples mintinstall "Programas" "$(icone programas mintinstall)" "loja;instalar;baixar;aplicativo;desinstalar"
simples xfce4-screenshooter "Tirar print" - "captura;tela;foto;recorte"
# a janela de Configurações é a do kit. A do Mint continua no sistema e volta com --desfazer
simples xfce-settings-manager "Configurações" - "ajustes;opções;painel de controle;som;volume;tela;brilho;letra;wi-fi;wifi;internet;rede;bluetooth;senha;foto;cor;tema;papel de parede;barra;mouse;teclado;impressora;imprimir;bateria;energia;segurança;atualizar;hora;data" \
  "/usr/bin/python3 -I $PASTA/ligeiro.py $PASTA/configuracoes.py"
# quem procura "som" no menu acha primeiro o que tem som no nome: cada página ganha o dela
ajuste(){ atalho "kit-ajuste-$1" "$2" "/usr/bin/python3 -I $PASTA/ligeiro.py $PASTA/configuracoes.py \"$3\"" "$4" Settings "$5" true; }
ajuste som "Volume e som" "Som" multimedia-volume-control "alto-falante;fone;microfone;mudo;áudio"
ajuste tela "Tela, brilho e letras" "Tela" preferences-desktop-display "fonte;tamanho;monitor;projetor;luz;noite"
ajuste rede "Wi-Fi e internet" "Rede e internet" preferences-system-network "wifi;rede;senha do wi-fi"
ajuste cores "Cores e papel de parede" "Personalização" preferences-desktop-wallpaper "tema;fundo;foto;claro;escuro;aparência"
ajuste conta "Senha e foto da conta" "Conta" system-users "usuário;perfil;nome"
ajuste atualizar "Atualizações do notebook" "Atualizações" system-software-update "atualizar;versão;novidade"
cat > "$APPS/kit-programa-do-windows.desktop" <<X
[Desktop Entry]
Type=Application
Name=Programa do Windows
NoDisplay=true
Exec=/usr/bin/python3 -I $PASTA/programa-do-windows.py %f
Icon=application-x-ms-dos-executable
MimeType=application/x-msdownload;application/vnd.microsoft.portable-executable;application/x-dosexec;application/x-ms-dos-executable;application/x-msi;
X
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null

# ---------- 4. janelas e bateria ----------
por xfce4-power-manager /xfce4-power-manager/show-panel-label int 1
wm(){ por xfwm4 "/general/$1" "$2" "$3"; }
wm use_compositing bool true        # a miniatura foi testada com isto ligado
wm show_frame_shadow bool false; wm show_popup_shadow bool false; wm show_dock_shadow bool false
for x in show-home show-filesystem show-trash; do por xfce4-desktop /desktop-icons/file-icons/$x bool false; done
wm button_layout string "|HMC"; wm title_alignment string left; wm workspace_count int 1
wm wrap_windows bool false          # arrastar até a beirada encaixa a janela na metade
por thunar /misc-status-bar-active-info uint 45 # rodapé das pastas: diz quantos estão ocultos (contava junto, e o número não batia) e sem os bytes
por thunar /misc-file-size-binary bool false    # tamanhos em GB, como vem escrito no pen drive
por thunar /misc-window-title-style string THUNAR_WINDOW_TITLE_STYLE_FOLDER_NAME_WITHOUT_THUNAR_SUFFIX # "Documentos", e não "Documentos - Thunar"
por thunar /last-location-bar string ThunarLocationButtons # no alto da pasta, botões "maria", "Documentos", "Escola", e não "/home/maria/Documentos/Escola"
# a janela de Salvar abria mais alta que a tela e escondia os botões. O GTK só usa o tamanho guardado se a posição
# também estiver guardada. Se ela já escolheu um tamanho que cabe, fica o dela
S=org.gtk.Settings.FileChooser
read -r X _ _ ALTO <<< "$(gsettings get $S window-position 2>/dev/null | tr -d '(),') $(gsettings get $S window-size 2>/dev/null | tr -d '(),')"
if [ "${X:--1}" -lt 0 ] || [ "${ALTO:-999}" -gt 620 ]; then
  gsettings set $S window-position "(253, 114)" 2>/dev/null; gsettings set $S window-size "(860, 540)" 2>/dev/null; fi

# ---------- 5. teclas iguais às do Windows ----------
tecla(){ por xfce4-keyboard-shortcuts "/commands/custom/$1" string "$2"; }
PRINT="/usr/bin/python3 -I $PASTA/tirar-print.py"
tecla "Print" "$PRINT -f"; tecla "<Alt>Print" "$PRINT -w"; tecla "<Shift>Print" "$PRINT -r"; tecla "<Super>Print" "$PRINT -f"; tecla "<Shift><Super>s" "$PRINT -r"
FECHAR="/usr/bin/python3 -I $PASTA/ligeiro.py $PASTA/configuracoes.py \"Fechar programa travado\""
tecla "<Primary><Alt>Delete" "$FECHAR"; tecla "<Primary><Shift>Escape" "$FECHAR"; tecla "<Super>e" "thunar"; tecla "<Super>l" "xflock4"
tecla "<Super>s" "/usr/bin/python3 -I $PASTA/ligeiro.py $PASTA/procurar.py"; tecla "<Super>a" "gapplication launch $ID"; tecla "<Super>i" "/usr/bin/python3 -I $PASTA/ligeiro.py $PASTA/configuracoes.py"
janela(){ # tecla, ação. Com duas teclas na mesma ação o Xfce só obedece uma, então as outras saem. O menu na tecla Windows é do ao-passar.py
  local c=xfce4-keyboard-shortcuts p dela; dela="$(xfconf-query -c $c -p "/xfwm4/custom/$1" 2>/dev/null)"
  [ -n "$ATUALIZAR" ] && [ -n "$dela" ] && [ "$dela" != "$2" ] && return 0 # a pessoa usa esta tecla para outra coisa
  while read -r p; do [ "$p" = "/xfwm4/custom/$1" ] || xfconf-query -c $c -p "$p" -r; done < <(xfconf-query -c $c -lv | awk -v a="$2" '/^\/xfwm4\/custom\// && $2 == a {print $1}')
  [ "$dela" = "$2" ] || xfconf-query -c $c -p "/xfwm4/custom/$1" -n -t string -s "$2"; }
if [ "${ATUALIZAR:-0}" -lt 6 ]; then # depois da versão 6, o que a pessoa mudar fica
  janela "<Super>Left" tile_left_key; janela "<Super>Right" tile_right_key; janela "<Super>Up" maximize_window_key
  janela "<Super>Down" hide_window_key; janela "<Super>d" show_desktop_key; fi
# teclado numérico já ligado: quem liga é a tela de senha. Com o Restore ligado o Xfce repetia o jeito em que a tecla estava quando a pessoa desligou
por keyboards /Default/Numlock bool true; por keyboards /Default/RestoreNumlock bool false

# ---------- 6. fundo do kit em cada tela, só na primeira vez ----------
if [ ! -f "$AJUSTES" ]; then
  for m in $(xrandr --query 2>/dev/null | awk '/ connected/{print $1}'); do
    B="/backdrop/screen0/monitor$m/workspace0"
    xfconf-query -c xfce4-desktop -p "$B/last-image" -n -t string -s "$PASTA/fundo-"
    xfconf-query -c xfce4-desktop -p "$B/image-style" -n -t int -s 5
  done; fi

# ---------- 7. barra, dock e cores, na posição e na cor que a pessoa escolheu ----------
for a in "${DOCKS[@]}"; do sed -i -e '/^Hidden=/d' -e '/^\[Desktop Entry\]/a Hidden=true' "$a"; done
pkill -u "$EU" -x plank 2>/dev/null
command -v dbus-send >/dev/null && dbus-send --session --type=method_call --dest=org.freedesktop.DBus / org.freedesktop.DBus.ReloadConfig
if [ -n "$ATUALIZAR" ] && [ -f "$AQUI/migrar.sh" ]; then bash "$AQUI/migrar.sh" "$ATUALIZAR" || exit 1; fi
if [ -n "$ATUALIZAR" ]; then COMO=--atualizar; else COMO=--montar; fi
python3 "$PASTA/posicao.py" $COMO || { echo "Não consegui montar a barra. Para voltar atrás: $AQUI/montar-visual.sh --desfazer"; exit 1; }
pgrep -u "$EU" -x xfdesktop >/dev/null && xfdesktop --reload
pkill -u "$EU" -f "$PASTA/ao-passar.py"
setsid -f sh -c "sleep 1; exec /usr/bin/python3 -I '$PASTA/ao-passar.py'" >/dev/null 2>&1 </dev/null
# ---------- 8. conferir ----------
if [ -n "$ATUALIZAR" ]; then # se a barra cair logo depois de abrir, sair com erro faz o atualizar.py voltar sozinho para a versão de antes
  sleep 4; barra(){ pgrep -u "$EU" -x xfce4-panel >/dev/null; }
  barra || { ligar_painel; sleep 4; barra; } || { echo "A barra não ficou de pé."; exit 1; }
  pgrep -u "$EU" -f "$PASTA/ao-passar.py" >/dev/null || { tecla Super_L xfce4-popup-whiskermenu; sleep 4; } # sem ele, a tecla Windows volta a ser do Xfce
  sleep 2.5 # o Xfce leva até 5 segundos para gravar no disco um ajuste que acabou de mudar
fi
sync # sem bateria, a luz pode acabar a qualquer hora
echo "Visual montado. Para voltar atrás: $AQUI/montar-visual.sh --desfazer"
