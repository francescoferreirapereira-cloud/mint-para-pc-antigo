#!/bin/bash
# Instala o kit no laboratório, atualiza, tenta enganar o atualizador, corta a luz no meio e volta atrás.
#   sudo testes/conferir.sh             as fotos ficam em testes/saida/
. "$(dirname "$0")/comum.sh"
servidor; publica 2; P="$W/pessoa"; velho "$P"; de_pacote 2 "$P"
pessoa_nova "$P"; for _ in $(seq 40); do [ -d "$H/.config/xfce4/xfconf" ] && break; sleep 1; done; sleep 6; cp -a "$H/.config" "$W/antes.$$" # o Xfce leva até 5 segundos para gravar

echo "Instalar"; x '~/Downloads/kit-notebook/montar-visual.sh' | tail -1; sleep 9; inteiro "1 instalar" 2
espera "atalhos que apontam para arquivo que não existe" "" "$(x 'for a in ~/.local/share/applications/*.desktop ~/.config/autostart/kit-*.desktop; do for f in $(sed -n "s/^\(Exec\|Icon\)=//p" $a | grep -o "/home/[^ \";]*"); do [ -e "$f" ] || case $f in */falta-escritorio*) ;; *) echo "$a: $f";; esac; done; done')"
for m in esquerda direita barra-embaixo windows embaixo; do x "python3 ~/.local/share/kit-visual/posicao.py --aplicar $m"; sleep 2; inteiro "2 posicao $m" 2; done
for c in 7b4fd6 2b69d9; do x "python3 ~/.local/share/kit-visual/central-rapida.py --cor '#$c' --painel"; sleep 2; done; inteiro "3 cores" 2
x "python3 ~/.local/share/kit-visual/central-rapida.py --cor '#2b69d9' --painel --programas Purple --pastas Red"; sleep 2
espera "programas roxos" Kit-escuro-7b4fd6 "$(x 'xfconf-query -c xsettings -p /Net/ThemeName')"; espera "pastas vermelhas" Mint-Y-Red "$(x 'xfconf-query -c xsettings -p /Net/IconThemeName')"
x "python3 ~/.local/share/kit-visual/central-rapida.py --cor '#2b69d9' --painel --programas igual --pastas Sand"; sleep 2; espera "programas na cor da barra" Kit-escuro-2b69d9 "$(x 'xfconf-query -c xsettings -p /Net/ThemeName')"
x "sed -i 's/\"tamanho\": 4/\"tamanho\": \"grande\"/' ~/.config/kit-visual.json; python3 ~/.local/share/kit-visual/posicao.py --atualizar"; sleep 2; espera "tamanho guardado pela versão 3" 62 "$(sed -n 's/^iconSize=//p' "$H/.config/xfce4/panel/docklike-20.rc")"
x "python3 ~/.local/share/kit-visual/posicao.py --aplicar embaixo --tamanho 4"; sleep 2; inteiro "3 tamanho" 2
echo "Enganar o atualizador"
recusa(){ local veio; veio="$(instala)"; espera "$1" "3 sim" "$veio $(grep -q "$2" "$R/tmp/i.txt" && echo sim || tail -1 "$R/tmp/i.txt")"; } # nome, pedaço do que ele tem que dizer
publica 3; printf x >> "$W/srv/kit-3.zip"; recusa "pacote trocado é recusado" "diferente do que foi publicado"
publica 3; sed -i 's/teste/outro/' "$W/srv/versao.json"; recusa "dados trocados são recusados" "não foi assinado"
assinante outra > "$W/pub/kit/chave"; CHAVE="$W/outra" publica 3; assinante chave > "$W/pub/kit/chave"; recusa "outra chave é recusada" "não foi assinado"
cp "$W/pub/kit/seguranca.py" "$W/bom"; echo 'raise RuntimeError("teste")' >> "$W/pub/kit/seguranca.py"; publica 3; cp "$W/bom" "$W/pub/kit/seguranca.py"; recusa "versão que não abre é recusada" "não passou no teste"
cp "$W/pub/kit/procurar.py" "$W/bom"; sed -i '/require_version("Gdk"/d' "$W/pub/kit/procurar.py"; publica 3; cp "$W/bom" "$W/pub/kit/procurar.py"; recusa "e a que só não abre onde também existe o GTK 4" "não passou no teste"
cp "$W/pub/kit/montar-visual.sh" "$W/bom"; sed -i 's/^# ---------- 7\. .*/exit 1/' "$W/pub/kit/montar-visual.sh"; publica 3; espera "versão que falha volta sozinha" 2 "$(instala)"; inteiro "4 depois das tentativas" 2
cp "$W/bom" "$W/pub/kit/montar-visual.sh"; sed -i 's/^# ---------- 8\. .*/ligar_painel(){ :; }; parar_painel/' "$W/pub/kit/montar-visual.sh"; publica 3; cp "$W/bom" "$W/pub/kit/montar-visual.sh"
espera "versão que deixa sem barra volta sozinha" 2 "$(instala)"; inteiro "4 depois de ficar sem barra" 2
echo "Cortar a luz"
for t in 0.1 0.5 0.8 1.5 3 5; do sleep 2; echo "# corte $t" >> "$W/pub/kit/central-rapida.py"; n=$(( $(numero) + 1 )); publica $n; corta $t; inteiro "5 corte $t" "$(numero)"; done
echo "Atualizar e voltar"
n=$(numero); publica $((n+1)); x "xfconf-query -c xfwm4 -p /general/workspace_count -s 3"; espera "atualiza" 0 "$(instala)"; inteiro "6 atualizar" $((n+1)); espera "respeita o que a pessoa mudou" 3 "$(x 'xfconf-query -c xfwm4 -p /general/workspace_count')"
volta >/dev/null; inteiro "7 voltar" "$n"
echo "Desfazer"; x '~/Downloads/kit-notebook/montar-visual.sh --desfazer' | tail -1; sleep 3; config(){ (cd "$1/xfce4" && find . -type f | sort | while read -r f; do echo "== $f"; cat "$f"; done) | sed 's/[0-9]\{11\}\.desktop/N.desktop/'; } # a barra do Xfce troca esses números sozinha
espera "configuração igual à de antes" "" "$(diff <(config "$W/antes.$$") <(config "$H/.config") | head -5)"
espera "não sobrou nada do kit nos atalhos" "" "$(cd "$H/.local/share" && grep -ls 'kit-visual\|X-Kit-Visual' applications/*.desktop ../../.config/autostart/*.desktop dbus-1/services/*; ls icons/hicolor/scalable/actions 2>/dev/null)"
espera "nenhum programa do kit ligado" "" "$(pgrep -u 1097 -af 'kit-visual' | head -3)"
desligar_servidor; fim
