#!/bin/bash
# Digita na tela de senha de verdade, com o LightDM e o PAM de verdade, e confere se ela entra, recusa e nunca tranca.
#   sudo PESSOA=conta testes/tela-de-senha.sh
# SÓ numa máquina virtual ou de teste, com o kit instalado, xdotool e imagemagick: troca a senha dessa conta várias
# vezes, reinicia o LightDM e, enquanto roda, a conta entra numa sessão de mentira no lugar da área de trabalho.
# Numa máquina virtual lenta, FOLGA=10 dá mais segundos para cada coisa acontecer.
# Num contêiner sem placa de vídeo, aponte xserver-command do LightDM para um Xvfb e ponha logind-check-graphical=false.
FOLGA=${FOLGA:-0}; : "${PESSOA:?Diga a conta de teste: sudo PESSOA=conta $0}"
[ "$(id -u)" = 0 ] && id "$PESSOA" >/dev/null || exit 1
export LC_ALL=C.UTF-8 PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
MEM=/var/lib/lightdm/.kit-tela.json; CONTA=/var/lib/AccountsService/users/$PESSOA; GUARDA="$(mktemp -d /var/tmp/kit-tela.XXXX)"
printf '#!/bin/sh\necho entrou >> /tmp/entradas.txt\nexec sleep 600\n' > /usr/local/bin/kit-teste; chmod 755 /usr/local/bin/kit-teste
printf '[Desktop Entry]\nName=Teste\nExec=/usr/local/bin/kit-teste\nType=Application\n' > /usr/share/xsessions/kit-teste.desktop
[ -e "$CONTA" ] && cp -a "$CONTA" "$GUARDA/conta"; printf '[User]\nSession=kit-teste\nXSession=kit-teste\nSystemAccount=false\n' > "$CONTA"; systemctl restart accounts-daemon
[ -e "$MEM" ] && mv "$MEM" "$GUARDA/memoria"
acabar(){ mv /usr/local/bin/kit-teste /usr/share/xsessions/kit-teste.desktop "$GUARDA/"; if [ -e "$GUARDA/conta" ]; then cp -a "$GUARDA/conta" "$CONTA"; else mv "$CONTA" "$GUARDA/conta-teste"; fi; systemctl restart accounts-daemon lightdm; }
trap acabar EXIT
export DISPLAY=:0 XAUTHORITY=/var/run/lightdm/root/:0
N=0; ERROS=0
diz(){ N=$((N+1)); if [ "$2" = "$3" ]; then echo "certo  $1"; else echo "ERRO   $1: esperava [$3], veio [$2]"; ERROS=$((ERROS+1)); fi; }
abre(){ : > /tmp/entradas.txt; chmod 666 /tmp/entradas.txt; systemctl reset-failed lightdm 2>/dev/null; systemctl restart lightdm; for i in $(seq 1 80); do { [ -n "$(xdotool search --onlyvisible --name "Tela do kit" 2>/dev/null)" ] || qual | grep -q comum; } && break; sleep .15; done; sleep ${1:-2}; }
qual(){ pgrep -f "^/usr/bin/python3 -I /usr/local/lib/kit-tela/tela.py" >/dev/null && echo kit; pgrep -f "^lightdm-gtk-greeter" >/dev/null && echo comum; }
entrou(){ for i in $(seq 1 $(((${1:-6+FOLGA})*5))); do grep -q entrou /tmp/entradas.txt && { echo sim; return; }; sleep .2; done; echo nao; }
tecla(){ for t in "$@"; do xdotool key "$t"; sleep .05; done; }
num(){ local s=$1 i; for i in $(seq 0 $((${#s}-1))); do tecla KP_${s:$i:1}; done; }
# teclas do teclado numérico pelo código físico, como o dedo aperta (com o Num Lock apagado viram setas)
declare -A COD=([0]=90 [1]=87 [2]=88 [3]=89 [4]=83 [5]=84 [6]=85 [7]=79 [8]=80 [9]=81)
fisico(){ local s=$1 i; for i in $(seq 0 $((${#s}-1))); do xdotool key ${COD[${s:$i:1}]}; sleep .06; done; }
memoria(){ cat "$MEM" 2>/dev/null; }
SENHA=73915826
echo "$PESSOA:$SENHA" | chpasswd

echo "== primeira vez: ainda não sabe o tamanho"
abre; diz "abre a tela do kit" "$(qual)" kit
tecla space; sleep .4; fisico $SENHA; diz "não corta antes de ela terminar" "$(entrou 1)" nao; diz "parou de digitar, entra sem Enter" "$(entrou)" sim
diz "guardou só o tamanho" "$(memoria)" "{\"$PESSOA\": 8}"
echo "== como no Windows"
abre; tecla space; sleep .4; fisico $SENHA; diz "espaço, 8 números e entra sem Enter" "$(entrou)" sim
abre; fisico $SENHA; diz "digitando direto, sem o espaço, também entra" "$(entrou)" sim
abre; diz "Num Lock já ligado" "$(xset q | grep -o 'Num Lock: *o[nf]*' | awk '{print $3}')" on
tecla Num_Lock; diz "apertei Num Lock e apagou" "$(xset q | grep -o 'Num Lock: *o[nf]*' | awk '{print $3}')" off
fisico $SENHA; diz "mesmo apagado escreve número e entra" "$(entrou)" sim
abre; xdotool type --delay 12 "$SENHA"; diz "digitando muito rápido" "$(entrou)" sim
abre 0; xdotool type --delay 30 "$SENHA"; diz "digitando assim que a tela aparece" "$(entrou)" sim
echo "== digitando antes de a tela aparecer"
# finge um HD bem lento: a tela só começa a carregar o GTK depois de 10 segundos, e a senha é digitada nesse meio tempo
cp /usr/local/lib/kit-tela/tela.py /tmp/tela.boa; sed -i 's/^import gi  # noqa.*/time.sleep(10)\nimport gi/' /usr/local/lib/kit-tela/tela.py
lenta(){ : > /tmp/entradas.txt; chmod 666 /tmp/entradas.txt; systemctl reset-failed lightdm 2>/dev/null; systemctl restart lightdm; for i in $(seq 1 80); do pgrep -f "^/usr/bin/python3 -I /usr/local/lib/kit-tela/tela.py" >/dev/null && break; sleep .1; done; sleep 4; }
aberta(){ xdotool search --onlyvisible --name "Tela do kit" 2>/dev/null | wc -l; }
lenta; diz "a tela ainda não apareceu" "$(aberta)" 0; fisico $SENHA; diz "e continua sem aparecer" "$(aberta)" 0; diz "guardou a senha inteira e entrou" "$(entrou 30)" sim
lenta; fisico 7391; for i in $(seq 1 80); do [ "$(aberta)" = 1 ] && break; sleep .15; done; sleep 1; fisico 5826; diz "metade antes, metade depois" "$(entrou)" sim
lenta; fisico 73999; tecla BackSpace BackSpace Num_Lock; fisico 15826; tecla ctrl+a; diz "corrigindo e com o Num Lock apagado" "$(entrou 30)" sim
lenta; fisico 1111; diz "só um pedaço errado não entra nem derruba a tela" "$(entrou 15) $(qual)" "nao kit"
cp /tmp/tela.boa /usr/local/lib/kit-tela/tela.py
diz "o registro não guarda o que foi digitado" "$(grep -rl "$SENHA" /var/log/lightdm/ | wc -l)" 0
echo "== errando"
abre; tecla space; sleep .3; fisico 73915820; sleep 4; diz "errada não entra" "$(entrou 1)" nao; diz "continua na tela do kit" "$(qual)" kit
fisico $SENHA; diz "depois do erro, a certa entra sozinha" "$(entrou)" sim
abre; tecla space; sleep .3; fisico 7391; tecla BackSpace BackSpace; fisico 915826; diz "apagando com a seta e corrigindo" "$(entrou)" sim
abre; tecla space; sleep .3; fisico 739; tecla Escape; sleep .5; fisico $SENHA; diz "Esc limpa e volta para a hora" "$(entrou)" sim
abre; tecla space; sleep .3; tecla Tab; fisico $SENHA; diz "foco no botão: número vai para a senha" "$(entrou)" sim
abre; for i in 1 2 3; do fisico 11111111; sleep $((4+FOLGA)); done; fisico $SENHA; diz "três erros e depois a certa" "$(entrou)" sim
echo "== a senha mudou de tamanho"
echo "$PESSOA:4826159370" | chpasswd
abre; fisico 4826159370; diz "a mais comprida entra de primeira, quando ela para de digitar" "$(entrou)" sim; diz "aprendeu o tamanho novo" "$(memoria)" "{\"$PESSOA\": 10}"
abre; fisico 4826159370; diz "agora entra sozinha de novo" "$(entrou)" sim
echo "$PESSOA:482615" | chpasswd
abre; fisico 482615; diz "a mais curta também" "$(entrou)" sim
abre; fisico 482615; diz "e na próxima entra sozinha" "$(entrou)" sim
echo "$PESSOA:Casa Verde-7ç" | chpasswd; echo '{}' > "$MEM"
abre; setxkbmap -model abnt2 -layout br; sleep .5; tecla space; sleep .3; xdotool type --delay 40 "Casa Verde-7ç"; diz "senha com letra, espaço e cedilha" "$(entrou)" sim
abre; setxkbmap -model abnt2 -layout br; sleep .5; tecla space; sleep .3; xdotool type --delay 40 "Casa Verde-7ç"; diz "e entra sozinha" "$(entrou)" sim
echo "$PESSOA:$SENHA" | chpasswd; echo "{\"$PESSOA\": 8}" > "$MEM"; chown lightdm: "$MEM"
echo "== nunca trancar do lado de fora"
abre; kill -9 $(pgrep -f "^/usr/bin/python3 -I /usr/local/lib/kit-tela/tela.py"); sleep $((3+FOLGA)); diz "programa morto: abre a tela comum" "$(qual)" comum
fisico 0; tecla BackSpace; xdotool type --delay 40 "$SENHA"; tecla Return; diz "e a tela comum deixa entrar" "$(entrou)" sim
abre; tecla space; sleep .3; fisico 7391; kill -SEGV $(pgrep -f "^/usr/bin/python3 -I /usr/local/lib/kit-tela/tela.py"); sleep $((3+FOLGA)); diz "programa quebrou no meio da senha" "$(qual)" comum
xdotool type --delay 40 "$SENHA"; tecla Return; diz "e ainda dá para entrar" "$(entrou)" sim
cp /usr/local/lib/kit-tela/tela.py /tmp/tela.boa; sed -i 's/^class Tela:/class Tela(/' /usr/local/lib/kit-tela/tela.py; abre $((3+FOLGA)); diz "arquivo com erro: tela comum" "$(qual)" comum; cp /tmp/tela.boa /usr/local/lib/kit-tela/tela.py
mv /usr/local/lib/kit-tela/tela.py /tmp/tela.fora; abre $((3+FOLGA)); diz "arquivo sumiu: tela comum" "$(qual)" comum; mv /tmp/tela.fora /usr/local/lib/kit-tela/tela.py
sed -i 's/^signal.alarm(45)/signal.alarm(3)/; s/^    Tela()/    time.sleep(500)/' /usr/local/lib/kit-tela/tela.py; systemctl restart lightdm; sleep $((8+FOLGA)); diz "travou antes de aparecer: tela comum" "$(qual)" comum; cp /tmp/tela.boa /usr/local/lib/kit-tela/tela.py
echo "== arquivos dela estragados"
mkdir -p /tmp/v; cp -a /var/lib/kit-visual/. /tmp/v/; head -c 5000 /dev/urandom > /var/lib/kit-visual/fundo.png; { head -c 300 /dev/urandom; printf '\n}}} @define-color kit_painel ;;; { nada'; } > /var/lib/kit-visual/cor.css; echo 'isto não é json' > "$MEM"
abre; diz "fundo, cor e memória estragados: abre assim mesmo" "$(qual)" kit; import -window root /tmp/estragado.png; tecla space; sleep .3; import -window root /tmp/estragado2.png; fisico $SENHA; diz "e entra" "$(entrou)" sim
cp -a /tmp/v/. /var/lib/kit-visual/; [ -e /tmp/v/cor.css ] || mv /var/lib/kit-visual/cor.css /tmp/v/ruim.css
abre; tecla ctrl+shift+i ctrl+shift+d; sleep 1; diz "ferramentas de programador não abrem" "$(xdotool search --onlyvisible --name -- 'nspe\|GTK' 2>/dev/null | wc -l)" 0
diz "tela do kit continua" "$(qual)" kit
echo "$N provas, $ERROS erro(s)"; [ $ERROS = 0 ]
