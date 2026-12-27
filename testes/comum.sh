# O que todos os testes do laboratório usam. Não é para rodar sozinho: ". comum.sh"
set -u
LAB="${LAB:-/var/tmp/kit-lab}"; R="$LAB/r"; H="$R/home/maria"; K="$H/.local/share/kit-visual"; W="$LAB/obra"; ERROS=0
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; KIT="$AQUI/../kit"
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY # nenhum teste usa a internet
[ -x "$LAB/x.sh" ] || { echo "Rode antes: sudo testes/laboratorio.sh"; exit 1; }
mkdir -p "$W" "$LAB/velhos" "$AQUI/saida"
velho(){ [ -e "$1" ] && mv "$1" "$LAB/velhos/$(date +%s%N)"; return 0; }
x(){ "$LAB/x.sh" "$1" 2>&1 | grep --line-buffered -v -i -E 'glycin|PyGI|from gi'; } # roda como a pessoa, dentro da sessão
espera(){ if [ "$2" = "$3" ]; then echo "  certo  $1"; else echo "  ERRO   $1 (esperava \"$2\", veio \"$3\")"; ERROS=$((ERROS+1)); fi; }
dentro(){ # roda na sessão o que vier na entrada, com o espera() também lá, e soma os erros
  { declare -f espera; echo 'ERROS=0'; cat; } > "$R/out/t.sh"; x 'bash /out/t.sh' | tee "$W/t.log"; ERROS=$((ERROS+$(grep -c '^  ERRO' "$W/t.log"))); }
foto(){ x "import -window root /out/f.png"; cp "$R/out/f.png" "$AQUI/saida/$(echo "$1" | tr ' ' _).png"; }
fim(){ echo; [ $ERROS = 0 ] && echo "TUDO CERTO" || { echo "$ERROS ERRO(S)"; exit 1; }; }

# pessoa nova, sem nada, com o kit de uma pasta em ~/Downloads/kit-notebook
pessoa_nova(){ pkill -9 -u 1097; sleep 1; velho "$H"; for s in etc/kit-notebook usr/local/sbin/kit-sistema var/lib/kit-notebook; do velho "$R/$s"; done # sobra de outro teste
  mkdir -p "$H/Downloads"; cp -r "$1" "$H/Downloads/kit-notebook"; chown -R 1097:1097 "$H"; "$LAB/entrar.sh"; }
montar(){ pessoa_nova "$KIT"; x 'bash ~/Downloads/kit-notebook/montar-visual.sh' | tail -1; sleep 9; }

# ---------- versões de mentira, com uma chave criada na hora. Não toca em publicado/ ----------
assinante(){ printf 'kit-notebook namespaces="kit-notebook" %s\n' "$(cut -d' ' -f1,2 "$W/$1.pub")"; }
servidor(){ for c in chave outra; do [ -e "$W/$c" ] || ssh-keygen -q -t ed25519 -N '' -C teste -f "$W/$c"; done
  velho "$W/pub"; velho "$W/srv"; mkdir -p "$W/pub/publicado" "$W/srv"; cp "$AQUI/../publicar.py" "$W/pub/"; cp -r "$KIT" "$W/pub/kit"; assinante chave > "$W/pub/kit/chave"
  desligar_servidor; ligar_servidor; }
ligar_servidor(){ (cd "$W/srv" && setsid -f python3 -m http.server --bind 127.0.0.1 8099 >/dev/null 2>&1 </dev/null); sleep .5; }
desligar_servidor(){ pkill -f 'http.server --bind 127.0.0.1 8099'; return 0; }
publica(){ printf '{"numero": %d}' $(($1-1)) > "$W/pub/publicado/versao.json"
  (cd "$W/pub" && python3 -I publicar.py --chave "${CHAVE:-$W/chave}" --novidade "teste" >/dev/null) && cp "$W/pub/publicado/"* "$W/srv/"; }
de_pacote(){ mkdir -p "$2/.pacote"; (cd "$2" && unzip -q "$W/srv/kit-$1.zip"); cp "$W/srv/kit-$1.zip" "$2/.pacote/kit.zip"; cp "$W/srv/"versao.json* "$2/.pacote/"; } # como chega no notebook
instala(){ x 'python3 ~/.local/share/kit-visual/atualizar.py --instalar >/tmp/i.txt 2>&1; echo $?' | tail -1; }
volta(){ x 'python3 ~/.local/share/kit-visual/atualizar.py --voltar >/tmp/i.txt 2>&1; echo $?' | tail -1; }
numero(){ sed -n 's/.*"numero": *\([0-9]*\).*/\1/p' "$K/versao.json" | head -1; }
barras(){ ps -u 1097 -o stat=,comm= | grep -v '^Z' | grep -c 'xfce4-panel$'; }
itens(){ for _ in $(seq 1 20); do [ "$(pgrep -u 1097 -f panel/wrapper-2.0 | wc -l)" = 5 ] && break; sleep .5; done; sleep 1.5; pgrep -u 1097 -f panel/wrapper-2.0 | wc -l; } # menu, bandeja, som, bateria e dock
inteiro(){ # nome, versão: está tudo de pé?
  espera "$1: versão $2" "$2" "$(numero)"; espera "$1: barra com os 5 itens de fora" 5 "$(itens)"; espera "$1: uma barra" 1 "$(barras)"
  x 'python3 ~/.local/share/kit-visual/central-rapida.py --provar >/dev/null 2>&1; echo $?' > "$W/r"; espera "$1: a central abre" 0 "$(tail -1 "$W/r")"
  espera "$1: nada pela metade" nao "$([ -e "$K/versoes/no-meio.json" ] && echo sim || echo nao)"; foto "$1"; }
corta(){ # segundos: começa a atualizar e a luz acaba tantos segundos depois de a troca começar. "fim": bem na hora em que ela acaba
  "$LAB/x.sh" "setsid -f python3 ~/.local/share/kit-visual/atualizar.py --${2:-instalar} >/tmp/i.txt 2>&1 </dev/null"
  for _ in $(seq 1 1000); do [ -e "$K/versoes/no-meio.json" ] && break; sleep .02; done
  if [ "$1" = fim ]; then for _ in $(seq 1 3000); do [ -e "$K/versoes/no-meio.json" ] || break; sleep .02; done; else sleep "$1"; fi
  "$LAB/entrar.sh"; sleep 14; }
