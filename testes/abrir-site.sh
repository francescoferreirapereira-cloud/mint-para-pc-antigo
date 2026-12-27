#!/bin/bash
# Os ícones do YouTube, Word e PowerPoint vão para a aba que já está aberta, sem abrir outro Firefox? São 16 situações, com o Firefox de verdade
# e sites de mentira no endereço certo. Precisa do laboratorio.sh e de openssl.
#   sudo FIREFOX=/pasta/do/firefox testes/abrir-site.sh      a pasta que sai do .tar.xz do site da Mozilla
. "$(dirname "$0")/comum.sh"
[ -x "${FIREFOX:-}/firefox" ] || { echo "Diga onde está o Firefox: sudo FIREFOX=/pasta/do/firefox $0"; exit 1; }
S="$W/site"; SITES="www.youtube.com word.cloud.microsoft powerpoint.cloud.microsoft login.live.com www.exemplo.com"
velho "$S"; mkdir -p "$S" "$R/opt" "$R/etc/firefox/policies"; velho "$R/opt/firefox"; cp -rL "$FIREFOX" "$R/opt/firefox"; ln -sfn /opt/firefox/firefox "$R/usr/local/bin/firefox"
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=Teste -keyout "$S/ca.key" -out "$S/ca.crt" 2>/dev/null
openssl req -newkey rsa:2048 -nodes -subj /CN=teste -keyout "$S/s.key" -out "$S/s.csr" 2>/dev/null
openssl x509 -req -days 30 -in "$S/s.csr" -CA "$S/ca.crt" -CAkey "$S/ca.key" -CAcreateserial -out "$S/s.crt" -extfile <(printf 'subjectAltName=%s\nextendedKeyUsage=serverAuth\n' "$(printf 'DNS:%s,' $SITES | sed 's/,$//')") 2>/dev/null
cp "$S/ca.crt" "$R/out/ca.crt"; chmod 644 "$R/out/ca.crt"; grep -q "$SITES" "$R/etc/hosts" 2>/dev/null || echo "127.0.0.1 localhost $SITES" >> "$R/etc/hosts"
# de fábrica ele guarda a sessão de 15 em 15 segundos; aqui, de 2 em 2, para o teste andar
cat > "$R/etc/firefox/policies/policies.json" <<'FIM2'
{"policies": {"Certificates": {"Install": ["/out/ca.crt"]}, "DisableAppUpdate": true, "OverrideFirstRunPage": "", "OverridePostUpdatePage": "", "DontCheckDefaultBrowser": true,
 "DisableTelemetry": true, "Preferences": {"browser.sessionstore.interval": {"Value": 2000, "Status": "default"}}}}
FIM2
cat > "$S/site.py" <<'FIM2'
import html, http.server, os, ssl
class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        quem, onde = self.headers.get("Host", "").split(":")[0], self.path
        if quem.endswith(".cloud.microsoft") and os.path.exists(os.environ["PEDE_CONTA"]):
            self.send_response(302)
            self.send_header("Location", "https://login.live.com/login.srf?volta=https%3A%2F%2F" + quem)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if onde.startswith("/apareceu"):
            with open(os.path.dirname(os.environ["PEDE_CONTA"]) + "/na-frente", "w") as arq:
                arq.write(onde)
        titulo = {"login.live.com": "Entrar na sua conta Microsoft", "www.youtube.com": "YouTube", "word.cloud.microsoft": "Word | Microsoft 365", "powerpoint.cloud.microsoft": "PowerPoint | Microsoft 365"}.get(quem, "Exemplo " + onde)
        if quem == "www.youtube.com" and onde.startswith("/watch"):
            titulo = "(3) Aula de matemática - YouTube"
        pagina = ("<!doctype html><meta charset=utf-8><title>%s</title><h1>%s%s</h1>" % (html.escape(titulo), quem, html.escape(onde)))
        if quem == "login.live.com":
            pagina += "<script>(document.onvisibilitychange = () => document.hidden || fetch('/apareceu' + location.search))()</script>"
        pagina = pagina.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(pagina)))
        self.end_headers()
        self.wfile.write(pagina)
    def log_message(self, *_):
        pass
site, segredo = http.server.ThreadingHTTPServer(("127.0.0.1", 443), Site), ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
segredo.load_cert_chain("s.crt", "s.key")
site.socket = segredo.wrap_socket(site.socket, server_side=True)
site.serve_forever()
FIM2
ligar_site(){ (cd "$S" && PEDE_CONTA="$R/out/pede-conta" exec python3 site.py >/dev/null 2>&1) & SITE=$!; sleep 1; kill -0 $SITE 2>/dev/null || { echo "A porta 443 está ocupada."; exit 1; }; }
montar; ligar_site
cat > "$R/out/abas.py" <<'FIM2'
import glob, importlib.util, os
guia = importlib.util.spec_from_file_location("site", os.path.expanduser("~/.local/share/kit-visual/abrir-site.py"))
kit = importlib.util.module_from_spec(guia)
guia.loader.exec_module(kit)
for pasta in kit.ligado():
    for janela in kit.sessao(pasta):
        for aba in janela["tabs"]:
            print(kit.paginas(aba)[0].get("url", ""), "NA FRENTE" * (aba is janela["tabs"][janela["selected"] - 1]))
FIM2
cat > "$R/out/firefox.sh" <<'FIM2'
abrir="python3 -I $HOME/.local/share/kit-visual/abrir-site.py"; YT="YouTube — Mozilla Firefox"; AULA="(3) Aula de matemática - YouTube — Mozilla Firefox"
janelas(){ for w in $(xprop -root _NET_CLIENT_LIST_STACKING | grep -o '0x[0-9a-f]*'); do xprop -id $w WM_CLASS 2>/dev/null | grep -qi '"firefox"' && echo $w; done; }
quantas(){ janelas | wc -l; }
frente(){ xprop -id "$(xprop -root _NET_ACTIVE_WINDOW | grep -o '0x[0-9a-f]*')" _NET_WM_NAME 2>/dev/null | cut -d'"' -f2; }
abas(){ python3 -I /out/abas.py 2>/dev/null | grep -c https://; }
ate(){ for _ in $(seq ${2:-80}); do [[ "$(frente)" == $1 ]] && return 0; sleep .25; done; return 1; }
gravou(){ for _ in $(seq 100); do [ "$(abas)" = $1 ] && return 0; sleep .3; done; echo "  (a sessão não chegou em $1 abas: $(abas))"; }
na_frente(){ for _ in $(seq 20); do grep -q "$1" /out/na-frente && { echo sim; return; }; sleep .2; done; echo nao; } # a própria página conta quando aparece: o título não diz, porque as duas têm o mesmo
nova(){ firefox --new-tab "https://www.exemplo.com/$1" >/dev/null 2>&1; sleep .4; }
parou(){ for _ in $(seq 60); do pgrep -u "$(id -u)" -f /opt/firefox/firefox >/dev/null || return 0; sleep .25; done; return 1; }
fecha(){ for w in $(janelas); do wmctrl -ic $w; sleep .3; done; parou || { pkill -u "$(id -u)" -f /opt/firefox/firefox; parou; }
  mkdir -p ~/velhos; for p in ~/.mozilla ~/.config/mozilla ~/.cache/mozilla; do [ -e $p ] && mv $p ~/velhos/$(date +%s%N); done; sleep 1; }
site(){ $abrir $1; sleep ${2:-.8}; }
FIM2
dentro <<'FIM2'
. /out/firefox.sh
echo "Firefox fechado, com pressa: três cliques"; $abrir youtube & sleep .09; $abrir youtube & sleep 1; $abrir youtube; ate "$YT"; wait; sleep 1.5; espera "uma janela" 1 "$(quantas)"; espera "com ele na frente" "$YT" "$(frente)"; gravou 1; espera "e uma aba só" 1 "$(abas)"
[ "$(frente)" = "$YT" ] || { echo "O site de mentira não abriu. Parei aqui."; exit; }
echo "Já está na frente"; site youtube; espera "fica como está" "$YT 1" "$(frente) $(quantas)"
echo "Aba atrás"; nova a; nova b; nova c; gravou 4; espera "(antes)" "Exemplo /c — Mozilla Firefox" "$(frente)"; site youtube; espera "foi para ela" "$YT" "$(frente)"
echo "Word sem aba, depois com ela atrás"; site word 2; ate "Word*"; espera "abriu uma aba na mesma janela" "Word | Microsoft 365 — Mozilla Firefox 1" "$(frente) $(quantas)"; nova d; gravou 6; site word; espera "voltou para ela" "Word | Microsoft 365 — Mozilla Firefox" "$(frente)"
echo "Aba 12 de 13"; fecha; firefox https://www.exemplo.com/1 >/dev/null 2>&1 & ate "Exemplo*"; for n in $(seq 2 11); do nova $n; done; firefox --new-tab "https://www.youtube.com/watch?v=2" >/dev/null 2>&1; sleep .5; nova 13; gravou 13; site youtube; espera "foi para a 12" "$AULA" "$(frente)"
echo "Janela minimizada, com a aba atrás"; nova 14; gravou 14; for w in $(janelas); do xdotool windowminimize $w; done; sleep 1; site youtube; espera "voltou e foi" "$AULA" "$(frente)"
echo "Janela minimizada, com a aba na frente"; for w in $(janelas); do xdotool windowminimize $w; done; sleep 1.5; site youtube; espera "voltou" "$AULA" "$(frente)"
echo "Tela cheia, com a aba atrás"; nova 15; gravou 15; xdotool key F11; sleep 1; site youtube; espera "foi" "$AULA" "$(frente)"; xdotool key F11; sleep 1
echo "Outro programa na frente"; nova 16; gravou 16; setsid -f mousepad >/dev/null 2>&1; ate "*Mousepad*"; sleep 1; site youtube; espera "foi" "$AULA" "$(frente)"; espera "não escreveu nada no outro programa" "" "$(xdotool search --onlyvisible --class mousepad getwindowname 2>/dev/null | grep '\*')"; pkill -x mousepad
echo "Duas janelas: a aba está atrás na janela de trás"; nova 17; firefox --new-window https://www.exemplo.com/z >/dev/null 2>&1; ate "Exemplo /z*"; gravou 18; espera "(duas janelas)" 2 "$(quantas)"; site youtube; espera "foi" "$AULA 2" "$(frente) $(quantas)"
echo "Sessão estragada"; nova 18; gravou 19; for f in ~/.mozilla/firefox/*/sessionstore-backups/recovery.jsonlz4 ~/.config/mozilla/firefox/*/sessionstore-backups/recovery.jsonlz4; do [ -e "$f" ] && head -c 300 "$f" > /tmp/x && cat /tmp/x > "$f"; done; site youtube 1.5; ate "$YT" 40; espera "abriu uma aba nova" "$YT 2" "$(frente) $(quantas)"
echo "Só uma janela privativa"; fecha; firefox --private-window https://www.exemplo.com/p >/dev/null 2>&1 & for _ in $(seq 60); do sleep .5; [ "$(quantas)" = 1 ] && break; done; sleep 2; site youtube 2; ate "$YT"; espera "abriu uma janela comum" "$YT 2" "$(frente) $(quantas)"
echo "Word e PowerPoint ainda pedindo para entrar na conta"; fecha; touch /out/pede-conta; site word 2; ate "Entrar*"; site powerpoint 2; nova e; gravou 3; site word; espera "Word: voltou para a aba dele" sim "$(na_frente word)"; site powerpoint; espera "PowerPoint: para a dele" sim "$(na_frente powerpoint)"; espera "sem abrir outra" 3 "$(abas)"; mv /out/pede-conta /tmp/
echo "Perfil no lugar novo do Firefox"; fecha; N=~/.config/mozilla/firefox/abc.default; mkdir -p $N; firefox --profile $N https://www.youtube.com/ https://www.exemplo.com/a >/dev/null 2>&1 & ate "YouTube*"; sleep 1; xdotool key ctrl+Tab; ate "Exemplo*"; gravou 2; sleep 3; site youtube; espera "foi" "$YT 1" "$(frente) $(quantas)"
echo "Perfil no lugar antigo"; fecha; N=~/.mozilla/firefox/abc.default; mkdir -p $N; firefox --profile $N https://www.youtube.com/ https://www.exemplo.com/a >/dev/null 2>&1 & ate "YouTube*"; sleep 1; xdotool key ctrl+Tab; ate "Exemplo*"; gravou 2; sleep 3; site youtube; espera "foi" "$YT 1" "$(frente) $(quantas)"
fecha
FIM2
kill $SITE; fim
