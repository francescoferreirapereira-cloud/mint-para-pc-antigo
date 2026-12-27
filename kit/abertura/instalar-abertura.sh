#!/bin/bash
# Troca a logo que aparece ao ligar por uma imagem feita na central (foto, frase e fundo).
#   sudo ./instalar-abertura.sh [NOME_DO_USUARIO] [IMAGEM.png]   sem imagem, usa a que já está instalada
#   sudo ./instalar-abertura.sh --desfazer
# É a única parte do kit que refaz o initramfs (o pacote que o Linux abre primeiro). Só refaz o do Linux mais novo: o do
# anterior fica intocado, para escolher em "Opções avançadas" ao ligar. O novo é feito ao lado, conferido e só então
# trocado, de uma vez: se a luz acabar no meio, o notebook liga com o velho.
set -u
[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }
AQUI="$(cd "$(dirname "$0")" && pwd)"
TEMAS=/usr/share/plymouth/themes; TEMA="$TEMAS/kit-abertura"
PROGRAMA=/usr/local/lib/kit-abertura  # fora do tema, porque a pasta do tema vai inteira para o pacote de ligar
CONF=/etc/lightdm/lightdm.conf.d/91-kit-abertura.conf
SERVICO=/etc/systemd/system/lightdm.service.d/kit-abertura.conf
SAIU="/var/lib/kit-visual-removido/$(date +%Y%m%d-%H%M%S)"
guardar(){ [ -e "$1" ] && mkdir -p "$SAIU" && mv -f -- "$1" "$SAIU/$(echo "$1" | tr / _)"; return 0; }

refazer(){ # o que tem que haver dentro do pacote novo
  local pacote versao novo dentro velho
  pacote="$(readlink -f /boot/initrd.img)"; versao="${pacote#/boot/initrd.img-}"; novo="$pacote.kit-novo"
  [ -s "$pacote" ] && [ -d "/lib/modules/$versao" ] || { echo "Não achei o pacote de ligar deste Linux."; return 1; }
  [ "$(df --output=avail -B1M /boot | tail -n 1)" -gt $(( $(stat -c %s "$pacote") / 1048576 * 3 + 200 )) ] || { echo "Falta espaço no disco."; return 1; }
  echo "Preparando a hora de ligar..."
  mkinitramfs -o "$novo" "$versao" >/dev/null 2>&1 && sync -f "$novo" || { guardar "$novo"; echo "Não consegui preparar."; return 1; }
  # tem que abrir inteiro, ter o que o velho tinha para achar o disco, e o tema certo
  dentro="$(lsinitramfs "$novo" 2>/dev/null)" && velho="$(lsinitramfs "$pacote" 2>/dev/null)" &&
    grep -qx init <<< "$dentro" && grep -q "$1" <<< "$dentro" &&
    [ "$(grep -c '\.ko' <<< "$dentro")" -ge "$(grep -c '\.ko' <<< "$velho")" ] || { guardar "$novo"; echo "O pacote novo saiu diferente do esperado. Não troquei."; return 1; }
  mv -f -- "$novo" "$pacote" && sync -f "$pacote"; }

desligar(){ # volta a escolha de tema para a que o Mint usa
  guardar "$CONF"; guardar "$SERVICO"
  update-alternatives --remove default.plymouth "$TEMA/kit-abertura.plymouth" >/dev/null 2>&1
  [ -s "$PROGRAMA/antes" ] && update-alternatives --set default.plymouth "$(cat "$PROGRAMA/antes")" >/dev/null 2>&1
  systemctl daemon-reload 2>/dev/null; return 0; }

if [ "${1:-}" = "--desfazer" ]; then
  [ -d "$TEMA" ] || { echo "A abertura do kit não está instalada. Não mudei nada."; exit 0; }
  desligar; refazer "plymouth/themes/" || { echo "A logo de antes volta quando o Linux atualizar."; }
  guardar "$TEMA"; guardar "$PROGRAMA"; sync
  echo "Pronto: ao ligar, volta a logo do Mint."
  exit 0
fi

IMAGEM="${2:-$TEMA/abertura.png}"
[ -s "$IMAGEM" ] || { echo "Falta a imagem: faça na central, em Cores e aparência, Tela de ligar."; exit 1; }
command -v mkinitramfs >/dev/null && command -v lsinitramfs >/dev/null || { echo "Este sistema liga de outro jeito. Não mudei nada."; exit 1; }
[ -e /usr/lib/x86_64-linux-gnu/plymouth/script.so ] && command -v lightdm >/dev/null || { echo "Falta o plymouth ou o lightdm. Não mudei nada."; exit 1; }

NOVA="$TEMA"; [ -d "$TEMA" ] || NOVA="$TEMAS/.kit-abertura-novo"
install -d -m755 "$NOVA"
for a in kit-abertura.plymouth kit-abertura.script ponto.png; do
  install -m644 "$AQUI/$a" "$NOVA/$a.novo" && mv -f -- "$NOVA/$a.novo" "$NOVA/$a" || exit 1; done
install -D -m755 "$AQUI/pintar.sh" "$PROGRAMA/pintar.sh"; install -m644 "$AQUI/pintar.py" "$PROGRAMA/pintar.py"
[ "$IMAGEM" -ef "$NOVA/abertura.png" ] || { install -m644 "$IMAGEM" "$NOVA/abertura.png.novo" && mv -f -- "$NOVA/abertura.png.novo" "$NOVA/abertura.png" || exit 1; }
[ "$NOVA" = "$TEMA" ] || mv -T -- "$NOVA" "$TEMA" || exit 1
# a mesma imagem sem compressão, para o pintar.py
python3 -I - "$TEMA/abertura.png" "$PROGRAMA" <<'FIM' || echo "AVISO: a tela vai ficar preta um instante antes da senha."
import os, sys
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf
foto = GdkPixbuf.Pixbuf.new_from_file(sys.argv[1])
larg, alt, passo, canais, pontos = foto.get_width(), foto.get_height(), foto.get_rowstride(), foto.get_n_channels(), foto.get_pixels()
cru = bytearray(larg * alt * 4)
for y in range(alt):
    linha = pontos[y * passo:y * passo + larg * canais]
    for saida, entrada in ((0, 2), (1, 1), (2, 0)):  # a tela guarda azul, verde, vermelho
        cru[y * larg * 4 + saida:(y + 1) * larg * 4:4] = linha[entrada::canais]
destino = sys.argv[2] + "/abertura-%dx%d.cru" % (larg, alt)
with open(destino + ".novo", "wb") as arq:
    arq.write(cru)
os.replace(destino + ".novo", destino)
FIM
# se a logo de antes tinha sido escolhida, e não a que o sistema põe sozinho, anota qual era para voltar nela
escolha="$(update-alternatives --query default.plymouth 2>/dev/null)"; antes="$(sed -n 's/^Value: //p' <<< "$escolha")"
case "$antes" in "$TEMA"/*|"") ;; *) guardar "$PROGRAMA/antes"; grep -q '^Status: manual' <<< "$escolha" && echo "$antes" > "$PROGRAMA/antes";; esac
update-alternatives --install "$TEMAS/default.plymouth" default.plymouth "$TEMA/kit-abertura.plymouth" 60 >/dev/null 2>&1 &&
  update-alternatives --set default.plymouth "$TEMA/kit-abertura.plymouth" >/dev/null 2>&1 || { echo "Não consegui escolher a abertura."; desligar; exit 1; }
if ! refazer "kit-abertura/abertura.png"; then desligar; echo "Continua a logo do Mint."; exit 1; fi
install -D -m644 "$AQUI/lightdm.conf" "$CONF"; install -D -m644 "$AQUI/servico.conf" "$SERVICO"; systemctl daemon-reload 2>/dev/null
sync
echo "Pronto. Aparece na próxima vez que ligar."
