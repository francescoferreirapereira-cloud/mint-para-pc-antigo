#!/bin/bash
# Procurar arquivos, Desfazer, foto em pé no fundo, cor tirada da foto, menu com letras grandes, esconder a dock e o pontinho de Atualizações, no laboratório.
#   sudo testes/procurar-e-desfazer.sh      As fotos ficam em testes/saida/
. "$(dirname "$0")/comum.sh"
KV='/usr/bin/python3 -I ~/.local/share/kit-visual'; CONF="setsid -f $KV/ligeiro.py ~/.local/share/kit-visual/configuracoes.py"
fecha(){ x 'pkill -f "kit-visual/[c]onfiguracoes.py"; sleep 1; true' >/dev/null; }
painel(){ x "xfconf-query -c xfce4-panel -p $1" | tail -1; }
guardado(){ python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1])).get(sys.argv[2]))' "$H/.config/kit-visual.json" "$1"; }
ponto(){ convert "$1" -crop "1x1+$2+$3" -depth 8 -format '%[fx:int(255*r)] %[fx:int(255*g)] %[fx:int(255*b)]' info:; }
cat > "$R/out/usa.py" <<'P'
"""usa.py ARQUIVO DO KIT, o que rodar: "m" é o módulo."""
import importlib.util, os, sys
onde = importlib.util.spec_from_file_location("m", os.path.expanduser("~/.local/share/kit-visual/") + sys.argv[1])
m = importlib.util.module_from_spec(onde)
onde.loader.exec_module(m)
print(eval(sys.argv[2]))
P
usa(){ printf '%s' "$2" > "$R/out/usa.txt"; x "/usr/bin/python3 -I /out/usa.py $1 \"\$(cat /out/usa.txt)\"" | tail -1; }
acha(){ usa procurar.py "'|'.join(os.path.basename(c) for _, c, _ in m.achar(list(m.nomes([m.CASA, m.LIXEIRA])), '$1'))"; }
montar
echo "Procurar arquivos"
PROC="setsid -f $KV/ligeiro.py ~/.local/share/kit-visual/procurar.py >/dev/null 2>&1; sleep 3"
avisos(){ x 'wmctrl -l' | grep -c 'Não abriu'; }; aberta(){ x 'wmctrl -l' | grep -c 'Procurar arquivos'; }
x 'mkdir -p ~/Documentos/Escola ~/Documentos/Contas ~/.local/share/Trash/files ~/.escondida; cd ~/Documentos; for a in "Contas/Boleto da água.pdf" "Escola/Trabalho de história.odt" "Copo dágua.txt" ~/.escondida/agua.txt ~/.local/share/Trash/files/"agua velha.txt"; do echo a > "$a"; done
   touch -d "2 days ago" "Contas/Boleto da água.pdf"'
espera "sem acento, os mais novos primeiro, a lixeira no fim, e nada do que é do sistema" "Copo dágua.txt|Boleto da água.pdf|agua velha.txt" "$(acha agua)"
espera "um pedaço do nome da pasta também vale" "Boleto da água.pdf" "$(acha 'contas boleto')"; espera "o que não existe" "" "$(acha 'nada disso')"
x "setsid -f $KV/ligeiro.py ~/.local/share/kit-visual/procurar.py %C3%A1gua >/out/p.log 2>&1; sleep 4; true"; foto "procurar 1"; espera "a janela abre" 1 "$(aberta)"
x 'xdotool key Escape; sleep 1; true'; espera "Esc fecha, e nada fica aberto" 0 "$(x 'pgrep -fc "kit-visual/[p]rocurar.py"' | tail -1)"; espera "sem erro" "" "$(grep -i 'erro\|traceback' "$R/out/p.log")"
espera "está nos fixados do menu, uma vez" 1 "$(x 'xfconf-query -c xfce4-panel -p /plugins/plugin-1/favorites' | grep -c kit-procurar)"
x 'xfce4-popup-whiskermenu; sleep 2; xdotool type boleto; sleep 1.5; true'; foto "procurar 2 menu"; x 'xdotool key Right; sleep .5; xdotool key Return; sleep 4; true'; foto "procurar 3"
espera "o menu leva a palavra para a janela" 1 "$(aberta)"; x 'xdotool key Escape; sleep .5; xdotool key super+s; sleep 4; true'; espera "Windows + S também abre" 1 "$(aberta)"; x 'xdotool key Escape; sleep .5; true'
x 'xfce4-popup-whiskermenu; sleep 2; xdotool type trabalho; sleep 1.5; true'; foto "procurar 4 menu"; x 'xdotool key Return; sleep 4; true'; espera "trabalho, no menu: Enter mostra os arquivos dela, e não um programa" 1 "$(aberta)"; x 'xdotool key Escape; sleep .5; true'
usou(){ printf '<bookmark href="file:///home/maria/%s" added="2026-01-0%dT10:00:00Z" modified="2026-01-0%dT10:00:00Z" visited="2026-01-0%dT10:00:00Z"><info><metadata owner="http://freedesktop.org"><mime:mime-type type="text/plain"/><bookmark:applications><bookmark:application name="x" exec="x" modified="2026-01-0%dT10:00:00Z" count="1"/></bookmark:applications></metadata></info></bookmark>' "$1" "$2" "$2" "$2" "$2"; }
{ printf '<?xml version="1.0" encoding="UTF-8"?><xbel version="1.0" xmlns:bookmark="http://www.freedesktop.org/standards/desktop-bookmarks" xmlns:mime="http://www.freedesktop.org/standards/shared-mime-info">'
  usou Documentos/Copo%20d%C3%A1gua.txt 1; usou Documentos/Contas/Boleto%20da%20%C3%A1gua.pdf 2; usou Documentos/apagado.txt 3; usou .escondida/agua.txt 4; echo '</xbel>'; } > "$H/.local/share/recently-used.xbel"; chown 1097:1097 "$H/.local/share/recently-used.xbel"
espera "sem nada escrito, os últimos que ela usou: sem os apagados nem os do sistema" "Boleto da água.pdf|Copo dágua.txt" "$(usa procurar.py "'|'.join(os.path.basename(c) for _, c, _ in m.ultimos())")"
x "$PROC; xdotool type copo; xdotool key Return; sleep 4; true"; espera "digitou e apertou Enter na hora: abre o que ela pediu" 1 "$(x 'wmctrl -l' | grep -c 'Copo dágua.txt')"
x 'echo a > ~/Documentos/"Prova nova.txt"; wmctrl -c "Copo dágua"; sleep 2; xdotool mousemove 985 213 click 1; sleep .5; xdotool type "prova nova"; sleep 1; true'; foto "procurar 5"; x 'xdotool key Return; sleep 4; true'
espera "voltou para a janela: o X apaga, dá para digitar na hora, e o arquivo que ela acabou de salvar aparece" 1 "$(x 'wmctrl -l' | grep -c 'Prova nova.txt')"; x 'wmctrl -c "Prova nova"; sleep 1; xdotool key Escape; sleep .5; true'
L="$H/.local/share/Trash"; na_lixeira(){ mkdir -p "$L/info" "$L/files"; echo "$2" > "$L/files/$1"; printf '[Trash Info]\nPath=%s\nDeletionDate=2026-01-02T10:00:00\n' "$3" > "$L/info/$1.trashinfo"; chown -R 1097:1097 "$L"; }
na_lixeira "receita.txt" da-lixeira /home/maria/Documentos/Doces%20da%20v%C3%B3/receita.txt; x "$PROC; xdotool type receita; sleep 1; true"; foto "procurar 6 lixeira"; x 'xdotool mousemove 948 302 click 1; sleep 2; true'; foto "procurar 7 restaurado"
espera "Restaurar devolve ao lugar de antes, mesmo se a pasta não existe mais, e a lixeira esquece dele" "da-lixeira 0 0" "$(cat "$H/Documentos/Doces da vó/receita.txt") $(ls "$L/files" | grep -c receita) $(ls "$L/info" | grep -c receita)"
x 'xdotool key Escape; sleep .5; true'; na_lixeira "receita.txt" outra /home/maria/Documentos/Doces%20da%20v%C3%B3/receita.txt
espera "já existe um com esse nome: ficam os dois" "receita (2).txt da-lixeira outra" "$(usa procurar.py "os.path.basename(m.restaurar(m.LIXEIRA + '/receita.txt'))") $(cat "$H/Documentos/Doces da vó/receita.txt") $(cat "$H/Documentos/Doces da vó/receita (2).txt")"
echo "Um programa que não abre"
cp "$K/procurar.py" "$W/bom"; sed -i '/require_version("Gdk"/d' "$K/procurar.py"; x "$PROC; true"; foto "nao abriu"
espera "aparece um aviso" 1 "$(avisos)"; x "$PROC; true"; espera "e um de cada vez" 1 "$(avisos)"; x 'xdotool key Return; sleep .6; true'; espera "Entendi fecha" 0 "$(avisos)"
usa atualizar.py "m.relatorio()" >/dev/null; espera "o defeito vai no relatório" sim "$(cat "$H"/*/"Relatório do notebook.txt" | grep -q 'procurar.py:.*ImportError' && echo sim)"
sed 's/        self.set_position(Gtk.WindowPosition.CENTER)/        raise ValueError("de \x27segredo.txt\x27")/' "$W/bom" > "$K/procurar.py"; x "$PROC; true"; espera "caiu ao montar a janela: também avisa" 1 "$(avisos)"
espera "não fica nada na memória" 0 "$(pgrep -u 1097 -af 'ligeiro.py.*procurar.py' | grep -vc 'bash -c')"; espera "e não anota nome de arquivo dela" "1 0" "$(grep -c 'ValueError: de …' "$K/erros.txt") $(grep -c segredo "$K/erros.txt")"; x 'xdotool key Return; sleep .6; true'; cp "$W/bom" "$K/procurar.py"
espera "o título das pastas é só o nome dela" THUNAR_WINDOW_TITLE_STYLE_FOLDER_NAME_WITHOUT_THUNAR_SUFFIX "$(x 'xfconf-query -c thunar -p /misc-window-title-style' | tail -1)"
espera "no alto da pasta, botões com os nomes, e não o endereço" ThunarLocationButtons "$(x 'xfconf-query -c thunar -p /last-location-bar' | tail -1)"
echo "Letras grandes, menu do tamanho certo, e Desfazer"
letras(){ echo "$(x 'xfconf-query -c xsettings -p /Xft/DPI' | tail -1) $(painel /plugins/plugin-1/menu-width) $(painel /plugins/plugin-1/menu-height)"; }
x "$CONF Tela >/out/conf.log 2>&1; sleep 6; xdotool mousemove 1085 241 click 1; sleep 3; true"; espera "muito grande" "124 940 696" "$(letras)"
x 'xfce4-popup-whiskermenu; sleep 2; true'; foto "letras 1 menu"; x 'xdotool key Escape; sleep .5; xdotool key ctrl+z; sleep 3; true'; espera "Ctrl + Z volta tudo" "96 810 600" "$(letras)"
x 'xfconf-query -c xfce4-panel -p /plugins/plugin-1/menu-width -s 700; xdotool mousemove 1085 241 click 1; sleep 3; true'; espera "se ela puxou a beirada do menu, fica o tamanho dela" "124 700 600" "$(letras)"
x 'xdotool key ctrl+z; sleep 3; xfconf-query -c xfce4-panel -p /plugins/plugin-1/menu-width -s 810; true'; fecha
echo "Barra: esconder sempre, e Desfazer"
some(){ painel /panels/panel-2/autohide-behavior; }
x "$CONF 'Barra e dock' >>/out/conf.log 2>&1; sleep 6; xdotool mousemove 1103 521 click 1; sleep 5; true"; espera "sempre" 2 "$(some)"; foto "esconder sempre"
x 'xdotool key ctrl+z; sleep 5; true'; espera "Ctrl + Z volta" 1 "$(some)"; x 'xdotool mousemove 1017 456 mousedown 1 mousemove 1050 456 mousemove 1100 456 sleep .3 mouseup 1; sleep 5; true'; espera "ícones maiores" 6 "$(guardado tamanho)"
x 'sleep 16; xdotool key ctrl+z; sleep 4; true'; espera "depois que o aviso some, Ctrl + Z não mexe em nada" 6 "$(guardado tamanho)"
lado(){ foto "$1"; convert "$R/out/f.png" -crop 14x14+411+632 -format %k info:; }; B='~/.config/xfce4/panel/launcher-7/br.kit.CentralRapida.desktop'
espera "sem novidade, sem pontinho" 1 "$(lado "pontinho 1")"; x "sed -i 's|/central.svg|/central-nova.svg|' $B; sleep 2"; espera "chegou versão nova: o pontinho aparece na hora" sim "$([ "$(lado "pontinho 2")" -gt 1 ] && echo sim)"
x "sed -i 's|/central-nova.svg|/central.svg|' $B; sleep 2"; espera "em dia: ele some" 1 "$(lado "pontinho 3")"; fecha
echo "Foto em pé no fundo, e a cor tirada dela"
convert -size 900x1600 xc:'#2e8b57' -fill '#ff0000' -draw 'rectangle 0,0 900,70' -fill '#0000ff' -draw 'rectangle 0,1530 900,1600' "$R/out/em-pe.jpg"
usa central-rapida.py "m.usar_foto('fundo', '/out/em-pe.jpg')" >/dev/null; F="$(ls "$K"/foto-*.jpg | tail -1)"
espera "do tamanho da tela" "1366 768" "$(identify -format '%w %h' "$F")"
mais(){ set -- $(ponto "$F" "$1" "$2"); [ "$1" -gt "$2" ] && [ "$1" -gt "$3" ] && echo vermelho && return; [ "$3" -gt "$1" ] && [ "$3" -gt "$2" ] && echo azul || echo verde; }
espera "aparece do alto ao pé" "vermelho azul" "$(mais 683 6) $(mais 683 762)"; espera "e nos lados é ela mesma" verde "$(mais 60 384)"
espera "a cor que mais aparece" "0.41" "$(usa central-rapida.py "'%.2f' % m.colorsys.rgb_to_hls(*(int(m.cor_da_foto('/out/em-pe.jpg')[i:i + 2], 16) / 255 for i in (1, 3, 5)))[0]")"
convert -size 800x600 xc:'#808080' "$R/out/cinza.jpg"; espera "foto sem cor vira o grafite" True "$(usa central-rapida.py "m.cor_da_foto('/out/cinza.jpg') == m.CORES[-1][1]")"
ERA="$(guardado cor)"; x "$CONF Personalização >>/out/conf.log 2>&1; sleep 6; xdotool mousemove 1117 501 click 1; sleep 6; true"; foto "cor da foto"
espera "a barra fica da cor da foto" "$(usa central-rapida.py "m.cor_da_foto(m.foto_de_fundo())") True" "$(guardado cor) $(guardado da_foto)"; x 'xdotool key ctrl+z; sleep 6; true'; espera "Ctrl + Z volta a cor" "$ERA False" "$(guardado cor) $(guardado da_foto)"
x 'xdotool mousemove 1078 436 click 1; sleep 6; true'; espera "voltar às ondas" "" "$(usa central-rapida.py "m.foto_de_fundo()")"; x 'xdotool key ctrl+z; sleep 4; true'; foto "foto de volta"
espera "Ctrl + Z traz a foto" "$(basename "$F")" "$(usa central-rapida.py "os.path.basename(m.foto_de_fundo())")"; fecha; espera "sem erro" "" "$(grep -i 'erro\|traceback' "$R/out/conf.log")"
espera "na cor preta dá para ver o que está marcado" True "$(usa central-rapida.py "(lambda c: (m.claridade([int(c['destaque'][i:i + 2], 16) / 255 for i in (1, 3, 5)]) + .05) / (m.claridade([int(c['bloco'][i:i + 2], 16) / 255 for i in (1, 3, 5)]) + .05) > 1.5)(m.paleta('#000000'))")"
espera "amarelo vira dourado, e não verde-oliva; as outras cores ficam" "0.12 #7b4fd6 #2c8a4b" "$(usa central-rapida.py "'%.2f %s %s' % (m.colorsys.rgb_to_hls(*(int(m.paleta(m.sem_oliva('#fff59d'))['destaque'][i:i + 2], 16) for i in (1, 3, 5)))[0], m.sem_oliva('#7b4fd6'), m.sem_oliva('#2c8a4b'))")"
echo "O que está marcado nas cores"
bolinha(){ foto "$1"; convert "$R/out/f.png" -crop 34x34+791+224 +repage "$W/$2.png"; }
x "$CONF Personalização >>/out/conf.log 2>&1; sleep 6; xdotool mousemove 640 700; sleep 1; true"; bolinha "cores 1" c1; x 'xdotool mousemove 844 241 click 1; sleep 6; xdotool mousemove 640 700; sleep .5; true'; bolinha "cores 2" c2
x 'xdotool key ctrl+z; sleep 6; true'; bolinha "cores 3" c3; fecha; espera "Ctrl + Z não deixa um contorno a mais na primeira cor" "0 sim" "$(compare -metric AE "$W/c1.png" "$W/c3.png" null: 2>&1 | cut -d' ' -f1) $([ "$(compare -metric AE "$W/c1.png" "$W/c2.png" null: 2>&1 | cut -d' ' -f1)" != 0 ] && echo sim)"
marcado(){ [ "$(ponto "$R/out/f.png" 850 "$1")" = "$(ponto "$R/out/f.png" 850 278)" ] && echo sim || echo nao; }
x "$CONF 'Programas e pastas' >>/out/conf.log 2>&1; sleep 6; true"; foto "igual 1"; ANTES="$(marcado 385)"; x 'xdotool mousemove 895 385 click 1; sleep 6; xdotool mousemove 640 700; sleep .5; true'; foto "igual 2"
espera "Igual à barra fica marcado depois do clique" "nao sim None" "$ANTES $(marcado 385) $(guardado pastas)"; fecha; espera "sem erro nenhum" "" "$(grep -i 'erro\|traceback' "$R/out/conf.log")"
x 'bash ~/Downloads/kit-notebook/montar-visual.sh --desfazer' | tail -n 1; espera "desfazer o kit tira o atalho" 0 "$(ls "$H/.local/share/applications" | grep -c kit-procurar)"
fim
