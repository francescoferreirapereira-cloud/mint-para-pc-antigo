#!/usr/bin/env python3
"""Central rápida: o painel de ajustes do dia a dia para o Linux Mint Xfce (GTK 3).

Abre pelo botão da barra:  gapplication launch br.kit.CentralRapida
O D-Bus liga o programa só quando ele é chamado. Depois de alguns minutos
fechado, ele sai sozinho da memória. Não acessa a internet e não usa root.
Todos os outros ajustes moram na janela de Configurações (configuracoes.py), que usa as funções daqui.

Também cuida das cores (barra, dock, janelas, pastas, fundo e tela de bloqueio):
  central-rapida.py --cor "#2b69d9" [--claro] [--fundo] [--programas VARIANTE] [--pastas VARIANTE]
VARIANTE é a cor do tema Mint-Y (Blue, Sand...); "igual" acompanha a cor da barra.
E das fotos escolhidas por ela para o fundo, o bloqueio e o perfil.
"""
import colorsys
import contextlib
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zlib

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

APP_ID = "br.kit.CentralRapida"
LARGURA = 360
MINUTOS_NA_MEMORIA = 10
MODO_CPU = "/usr/local/sbin/modo-cpu"  # criado na parte de desempenho; opcional
NOITE, DIA = "4200", "6500"  # cor da tela com e sem a luz noturna
AO_LADO = os.path.dirname(os.path.abspath(__file__))

PASTA = os.path.expanduser("~/.local/share/kit-visual")
AJUSTES = os.path.expanduser("~/.config/kit-visual.json")
GTK_CSS = os.path.expanduser("~/.config/gtk-3.0/gtk.css")
BLOQUEIO = "/var/lib/kit-visual"  # criado pela instalação da tela de bloqueio; opcional
COR_PADRAO = "#2b69d9"

# nome na prateleira, cor, variante do tema Mint-Y
CORES = (
    ("Azul", "#2b69d9", "Blue"),
    ("Roxo", "#7b4fd6", "Purple"),
    ("Rosa", "#c9387f", "Pink"),
    ("Vermelho", "#c43a3a", "Red"),
    ("Laranja", "#b9591a", "Orange"),
    ("Verde", "#2a7f4c", ""),
    ("Turquesa", "#117d8c", "Teal"),
    ("Grafite", "#5c6678", "Grey"),
)
AMARELO = "Sand"  # o amarelo das pastas do Mint-Y; a barra não tem, porque letra branca some nele
CORES_JANELAS = CORES + (("Amarelo", "#c8912f", AMARELO),)


def claridade(rgb):
    canais = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * canais[0] + 0.7152 * canais[1] + 0.0722 * canais[2]


def para_hex(rgb):
    return "#%02x%02x%02x" % tuple(round(255 * max(0, min(1, c))) for c in rgb)


def sem_oliva(cor):
    """Amarelo escurecido vira verde-oliva, e a barra é sempre escura: puxa o amarelo para o dourado."""
    matiz, luz, forca = colorsys.rgb_to_hls(*(int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    return para_hex(colorsys.hls_to_rgb(0.117, luz, forca)) if 0.117 < matiz < 0.17 else cor


def paleta(cor, claras=False):
    """Monta todos os tons a partir de uma cor, sempre com letra legível. claras: para a janela de Configurações quando
    as janelas são claras; a barra, o menu e a central são sempre escuros."""
    rgb = [int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    matiz, luz, forca = colorsys.rgb_to_hls(*rgb)
    luz = max(luz, 0.40)  # mais escuro que isto, o que está marcado fica igual ao que não está
    while 1.05 / (claridade(colorsys.hls_to_rgb(matiz, luz, forca)) + 0.05) < 4.6 and luz > 0.05:
        luz -= 0.01
    fator = min(1.0, forca / 0.55)

    def tom(l, f):
        return para_hex(colorsys.hls_to_rgb(matiz, l, f * fator))

    destaque, destaque2 = (para_hex(colorsys.hls_to_rgb(matiz, luz - menos, forca)) for menos in (0, 0.05))
    if claras:
        return {
            "destaque": destaque, "destaque2": destaque2, "claro": destaque,
            "barra": tom(0.915, 0.45), "ceu": tom(0.965, 0.50), "painel": "#ffffff", "controle": "#ffffff",
            "passou": tom(0.885, 0.45), "bloco": tom(0.86, 0.42), "bloco2": tom(0.89, 0.40), "borda": tom(0.80, 0.35),
            "trilho": tom(0.74, 0.25), "texto": "#1a2233", "texto2": tom(0.32, 0.22),
        }
    return {
        "destaque": destaque, "destaque2": destaque2,
        "barra": tom(0.116, 0.63), "painel": tom(0.165, 0.50), "controle": tom(0.216, 0.49),
        "passou": tom(0.243, 0.45), "bloco": tom(0.267, 0.456), "bloco2": tom(0.32, 0.44),
        "borda": tom(0.33, 0.43), "trilho": tom(0.367, 0.37), "claro": tom(0.71, 0.95),
        "texto": "#f2f6ff", "texto2": tom(0.82, 0.45),
        "ceu": tom(0.155, 0.59), "onda1": tom(0.23, 0.61), "onda2": tom(0.31, 0.63),
        "onda3": tom(0.39, 0.63), "lua": tom(0.80, 0.95),
    }


CSS = """
window.central { background-color: transparent; }
.central-caixa { background-color: {painel}; border: 1px solid {borda}; border-radius: 18px;
  padding: 16px; color: {texto}; font-size: 14px; }
.central-caixa label { color: {texto}; text-shadow: none; }
.central-caixa button { background-image: none; background-color: transparent; border: none;
  box-shadow: none; text-shadow: none; padding: 0; min-height: 0; min-width: 0;
  outline-color: {claro}; outline-style: solid; outline-width: 2px; outline-offset: -2px; -gtk-outline-radius: 13px; }
.central-caixa button:disabled { opacity: .45; }
.central-caixa scrolledwindow, .central-caixa viewport { background-color: transparent; border: none; }
.central-caixa button.bloco { background-color: {bloco}; border-radius: 14px; padding: 12px 14px; }
.central-caixa button.bloco:hover { background-color: {bloco2}; }
.central-caixa button.bloco:checked { background-color: {destaque}; outline-color: {texto}; }
.central-caixa button.bloco:checked:hover { background-color: {destaque2}; }
.central-caixa .nome { font-weight: 600; }
.central-caixa .titulo { font-weight: 600; font-size: 16px; }
.central-caixa .estado { font-size: 12px; }
.central-caixa .controles { background-color: {controle}; border-radius: 14px; padding: 12px 14px; }
.central-caixa scale { padding: 6px 2px; }
.central-caixa scale trough { background-image: none; background-color: {trilho}; border: none;
  border-radius: 4px; min-height: 6px; box-shadow: none;
  outline-color: {texto}; outline-style: solid; outline-width: 2px; outline-offset: 6px; -gtk-outline-radius: 9px; }
.central-caixa scale value { color: {texto2}; font-size: 12px; margin-left: 10px; }
.central-caixa scale highlight { background-image: none; background-color: {claro}; border: none; border-radius: 4px; }
.central-caixa scale slider { background-image: none; background-color: {claro}; border: none; box-shadow: none;
  min-width: 16px; min-height: 16px; margin: -5px; border-radius: 9px; }
.central-caixa button.linha { border-radius: 10px; padding: 0 10px; min-height: 42px; }
.central-caixa button.linha:hover { background-color: {passou}; }
.central-caixa .dica { font-size: 12px; color: {texto2}; }
.central-caixa .novidade .dica { font-weight: 600; color: {texto}; }
.central-caixa button.energia { background-color: {controle}; border-radius: 12px; min-height: 44px; }
.central-caixa button.energia label { font-size: 13px; }
.central-caixa button.energia:hover { background-color: {bloco2}; }
.central-caixa button.principal { background-color: {destaque}; outline-color: {texto}; }
.central-caixa button.principal:hover { background-color: {destaque2}; }
.central-caixa button.confirma { background-color: #b3261e; outline-color: {texto}; }
.central-caixa button.confirma:hover { background-color: #c93a31; }
"""

# barra, dock, janelinhas, menu e avisos do Xfce, na mesma paleta
CSS_XFCE = """
.xfce4-panel.background { background-image: none; border: none; color: {texto}; }
.xfce4-panel button, .xfce4-panel label { color: {texto}; text-shadow: none; }
.xfce4-panel button { background-image: none; background-color: transparent; border: none; box-shadow: none; border-radius: 9px; }
.xfce4-panel button:hover { background-color: {passou}; }
.xfce4-panel button:checked, .xfce4-panel button:active { background-color: {bloco}; }
.xfce4-panel menubar, .xfce4-panel menubar > menuitem { background-color: transparent; }
.xfce-docklike-window { background-color: transparent; }
.xfce-docklike-window .menu { background-color: {painel}; border: 1px solid {borda}; border-radius: 14px; }
.xfce-docklike-window .menu_item { color: {texto}; background-color: transparent; padding: 8px; }
.xfce-docklike-window .menu_item label { color: {texto}; }
.xfce-docklike-window .hover_menu_item { background-color: {bloco}; }
.xfce-docklike-window .active_menu_item { background-color: {controle}; }
#whiskermenu-window, #whiskermenu-window > * { background-color: transparent; background-image: none; box-shadow: none; }
#whiskermenu-window > frame, #whiskermenu-window > stack > frame { background-color: {painel}; }
#whiskermenu-window frame > border { border: 1px solid {borda}; border-radius: 18px; }
#whiskermenu-window { color: {texto}; }
#whiskermenu-window label { color: {texto}; }
#whiskermenu-window scrolledwindow, #whiskermenu-window viewport, #whiskermenu-window stack,
#whiskermenu-window .launchers-pane { background-color: transparent; border: none; }
#whiskermenu-window .search-area { padding: 8px 8px 4px 8px; }
#whiskermenu-window entry { background-image: none; background-color: {barra}; border: 1px solid {trilho}; border-radius: 20px;
  color: {texto}; box-shadow: none; min-height: 38px; padding: 0 14px; font-size: 15px; }
#whiskermenu-window entry:focus { border-color: {claro}; }
#whiskermenu-window entry image { color: {texto2}; }
#whiskermenu-window .launchers { background-color: transparent; color: {texto}; padding: 6px; }
#whiskermenu-window .launchers:hover, #whiskermenu-window .launchers.cell:hover { background-color: {passou}; border-radius: 12px; }
#whiskermenu-window .launchers:selected, #whiskermenu-window .launchers.cell:selected { background-color: {bloco}; color: #ffffff; border-radius: 12px; }
#whiskermenu-window .categories { margin: 0 8px; }
/* "Não foram encontradas aplicações" vinha numa faixa laranja, com cara de erro */
#whiskermenu-window infobar, #whiskermenu-window infobar > revealer > box { background-color: transparent; background-image: none; border: none; box-shadow: none; }
#whiskermenu-window infobar label { color: {texto2}; }
#whiskermenu-window button { background-image: none; background-color: transparent; border: none; box-shadow: none; color: {texto};
  border-radius: 12px; padding: 7px 10px; }
#whiskermenu-window button:hover { background-color: {passou}; }
#whiskermenu-window button:checked { background-color: {bloco}; }
#whiskermenu-window .title-area { background-color: {barra}; border-radius: 0 0 17px 17px; padding: 10px 14px; margin-top: 6px; }
/* os botões do rodapé usam os desenhos de icones/menu, que têm o mesmo nome dos do Xfce com -symbolic no fim */
#whiskermenu-window .title-area button { min-width: 30px; min-height: 30px; padding: 5px 7px; }
#whiskermenu-window .commands-area image { -gtk-icon-style: symbolic; }
/* os avisos e a barrinha do volume e do brilho. O desenho vem sempre com 48 pixels: aqui ele encolhe junto com a caixa */
#XfceNotifyWindow { background-image: none; background-color: {barra}; border: 1px solid {borda}; border-radius: 20px; color: {texto}; }
#XfceNotifyWindow label { color: {texto}; }
#XfceNotifyWindow label#summary { font-weight: 600; }
#XfceNotifyWindow image { -gtk-icon-transform: scale(.58); margin: -10px; }
#XfceNotifyWindow button { background-image: none; background-color: {bloco}; border: none; border-radius: 9px; box-shadow: none; padding: 5px 14px; }
#XfceNotifyWindow button:hover { background-color: {borda}; }
#XfceNotifyWindow progressbar trough { background-image: none; background-color: {trilho}; border: none; border-radius: 4px; min-height: 6px; }
#XfceNotifyWindow progressbar progress { background-image: none; background-color: {claro}; border: none; border-radius: 4px; min-height: 6px; }
"""

FUNDO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="{larg}" height="{alt}" viewBox="0 0 1366 768" preserveAspectRatio="xMidYMid slice">'
    '<rect width="1366" height="768" fill="{ceu}"/><circle cx="1010" cy="250" r="92" fill="{lua}"/>'
    '<path d="M0 400 C220 290 420 440 690 350 S1120 260 1366 360 V768 H0Z" fill="{onda1}"/>'
    '<path d="M0 510 C260 410 480 560 780 460 S1180 420 1366 500 V768 H0Z" fill="{onda2}"/>'
    '<path d="M0 640 C300 540 560 690 860 600 S1220 570 1366 630 V768 H0Z" fill="{onda3}"/></svg>'
)


def letras():
    """Quantas vezes maiores que o normal estão as letras. O que está escrito em px não acompanha o ajuste sozinho."""
    ajustes = Gtk.Settings.get_default()
    pontos = ajustes.get_property("gtk-xft-dpi") / 1024 if ajustes else 0
    return min(1.5, max(1, pontos / 96))


def pintar(modelo, tons):
    maior = letras()
    modelo = re.sub(r"font-size: (\d+)px", lambda m: "font-size: %dpx" % round(int(m.group(1)) * maior), modelo)
    return re.sub(r"\{(\w+)\}", lambda m: str(tons[m.group(1)]) if m.group(1) in tons else m.group(0), modelo)


def guardada(chave, pintar_agora):
    """Uma imagem pronta, guardada em pontos. No Ubuntu 26.04 quem lê SVG e PNG é outro programa (glycin), que abre só para isso:
    aqui ele só é chamado na primeira vez. chave: o próprio SVG, ou o que muda quando a imagem muda."""
    chave = chave.encode()
    pasta = PASTA + "/pinturas"
    arquivo = "%s/%08x" % (pasta, zlib.crc32(chave))
    with contextlib.suppress(OSError, ValueError):
        with open(arquivo, "rb") as arq:
            largura, altura, linha, alfa, letras_da_chave = map(int, arq.readline(80).split())
            dela, pontos = arq.read(letras_da_chave), arq.read()
        if dela == chave and largura > 0 and len(pontos) == linha * (altura - 1) + largura * (3 + alfa):  # inteira, e é esta mesmo
            return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(pontos), GdkPixbuf.Colorspace.RGB, bool(alfa), 8, largura, altura, linha)
    imagem = pintar_agora()
    with contextlib.suppress(OSError):  # HD cheio: fica para a próxima
        medidas = (imagem.get_width(), imagem.get_height(), imagem.get_rowstride(), imagem.get_has_alpha(), len(chave))
        gravar(arquivo, b"%d %d %d %d %d\n" % medidas + chave + imagem.read_pixel_bytes().get_data())
        for velha in sorted(glob.glob(pasta + "/*"), key=os.path.getmtime)[:-80]:  # cores que a pessoa já trocou
            os.remove(velha)
    return imagem


def ler_svg(svg):
    return GdkPixbuf.Pixbuf.new_from_stream(Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(svg.encode())), None)


def pintura(svg):
    return guardada(svg, lambda: ler_svg(svg))


ICONES = {
    "wifi": "M3 9C8 4 16 4 21 9M6.5 13C10 10 14 10 17.5 13M12 18H12.01",
    "estudo": "M3 5H10L12 7L14 5H21V19H14L12 21L10 19H3ZM12 7V21",
    "noite": "M20 14A8 8 0 1 1 10 4A7 7 0 0 0 20 14Z",
    "cpu": "M13 3L5 14H11L10 21L19 10H13Z",
}


def desenho(nome, escala=1):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="{0}" height="{0}" viewBox="0 0 24 24">'
        '<path d="{1}" fill="none" stroke="#ffffff" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    ).format(22 * escala, ICONES[nome])
    return Gtk.Image.new_from_pixbuf(pintura(svg))


def rodar(comando, retorno=None, entrada=None):
    """Roda um comando sem travar a janela. retorno(ok, texto). entrada: o que o comando vai perguntar, como uma senha,
    que assim não aparece na lista de programas abertos."""
    if not shutil.which(comando[0]):
        if retorno:
            retorno(False, "")
        return
    lancador = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE
                                          | (Gio.SubprocessFlags.NONE if entrada is None else Gio.SubprocessFlags.STDIN_PIPE))
    lancador.setenv("LC_ALL", "C.UTF-8", True)  # em inglês para ler a resposta, mas com acento nos nomes
    try:
        processo = lancador.spawnv(comando)
    except GLib.Error:
        if retorno:
            retorno(False, "")
        return

    def fim(proc, resultado):
        try:
            _, saida, _ = proc.communicate_utf8_finish(resultado)
            bom = proc.get_successful()
        except GLib.Error:
            saida, bom = "", False
        if retorno:
            retorno(bom, (saida or "").strip())

    processo.communicate_utf8_async(entrada, None, fim)


def abrir(comando):
    """Abre um programa solto da central."""
    try:
        GLib.spawn_async(comando, flags=GLib.SpawnFlags.SEARCH_PATH
                         | GLib.SpawnFlags.STDOUT_TO_DEV_NULL | GLib.SpawnFlags.STDERR_TO_DEV_NULL)
    except GLib.Error:
        pass


def primeiro(*opcoes):
    for opcao in opcoes:
        if shutil.which(opcao[0]):
            return opcao
    return None


def ler_ajustes():
    """Escolhas salvas. Completa o que faltar, sem jogar fora o que as outras páginas guardaram.
    programas e pastas: variante do Mint-Y, ou None para acompanhar a cor da barra. da_foto: a cor acompanha a foto de fundo."""
    dados = {"cor": COR_PADRAO, "claro": False, "programas": None, "pastas": AMARELO}
    try:
        with open(AJUSTES) as arq:
            dados.update(json.load(arq))
    except (OSError, ValueError, TypeError):
        pass
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(dados["cor"])):
        dados["cor"] = COR_PADRAO
    return dados


def xfconf(*args):
    try:
        return subprocess.run(["xfconf-query", *args], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def gravar(caminho, conteudo):
    """Grava num arquivo temporário e troca de uma vez, para nunca deixar pela metade."""
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    novo = caminho + ".novo"
    with open(novo, "wb" if isinstance(conteudo, bytes) else "w") as arq:
        arq.write(conteudo)
    os.chmod(novo, 0o644)
    os.replace(novo, caminho)


def variante_mint(cor):
    """Nome do tema Mint-Y mais parecido com a cor escolhida."""
    for _, tom, variante in CORES:
        if tom == cor.lower():
            return variante
    rgb = [int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    matiz, _, forca = colorsys.rgb_to_hls(*rgb)
    if forca < 0.2:
        return "Grey"

    def distancia(item):
        outro = colorsys.rgb_to_hls(*[int(item[1][i:i + 2], 16) / 255 for i in (1, 3, 5)])[0]
        return min(abs(matiz - outro), 1 - abs(matiz - outro))

    return min(CORES[:-1], key=distancia)[2]


def tema_existe(nome, pasta):
    return any(os.path.isdir(os.path.join(raiz, nome)) for raiz in
               ("/usr/share/" + pasta, os.path.expanduser("~/." + pasta), os.path.expanduser("~/.local/share/" + pasta)))


# ponta esquerda do pedaço da bandeja, quando a barra está flutuando
BANDEJA_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="18" height="40" viewBox="0 0 18 40">
<path d="M20 4.5H16A15.5 15.5 0 0 0 16 35.5H20" fill="{barra}" stroke="{borda}"/></svg>"""


def barra_sem_fundo(dados):
    """Flutuando ou transparente, o painel não tem fundo: quem pinta os pedaços é o gtk.css (veja posicao.py)."""
    return dados.get("posicao") != "windows" and dados.get("estilo_barra", "flutuando") != "cheia"


def aplicar_cor(cor, claro=False, forcar_fundo=False, largura=1366, altura=768, partes=None):
    """Pinta barra, dock, menu, janelas, pastas, papel de parede e tela de bloqueio."""
    tons = paleta(cor)
    # 1. barra, dock e menu: bloco marcado dentro do gtk.css da pessoa
    marca = ("/* kit-visual: inicio */", "/* kit-visual: fim */")
    try:
        with open(GTK_CSS) as arq:
            atual = arq.read()
    except OSError:
        atual = ""
    atual = re.sub(re.escape(marca[0]) + r".*?" + re.escape(marca[1]) + r"\n?", "", atual, flags=re.S)
    extra = ""
    try:
        with open(os.path.join(PASTA, "dock.css")) as arq:
            extra = arq.read()
    except OSError:
        pass
    gravar(PASTA + "/icones/bandeja.svg", pintar(BANDEJA_SVG, tons))
    gravar(GTK_CSS, atual + marca[0] + pintar(CSS_XFCE + extra, tons) + marca[1] + "\n")
    with contextlib.suppress(GLib.Error):  # quem mostra os avisos só lê o gtk.css ao abrir: sai, e o próximo aviso chama de novo
        Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
            "org.xfce.Notifyd", "/org/xfce/Notifyd", "org.xfce.Notifyd", "Quit", None, None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None)
    # a barra muda de cor na hora; a dock é pintada pelo gtk.css
    barra = [str(int(tons["barra"][i:i + 2], 16) / 255) for i in (1, 3, 5)] + ["0" if barra_sem_fundo(ler_ajustes()) else "1"]
    for n in (1, 3, 4):  # a barra é feita de três painéis encostados (veja posicao.py)
        xfconf("-c", "xfce4-panel", "-p", "/panels/panel-%d/background-rgba" % n, "-n", "-a",
               *[parte for canal in barra for parte in ("-t", "double", "-s", canal)])
    # 2. papel de parede: só troca se for o do kit (foto escolhida por ela fica)
    svg = pintar(FUNDO_SVG, dict(tons, larg=largura, alt=altura))
    fluxo = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(svg.encode()))
    ok, png = GdkPixbuf.Pixbuf.new_from_stream(fluxo, None).save_to_bufferv("png", [], [])
    fundo = os.path.join(PASTA, "fundo-%s.png" % cor[1:].lower())
    gravar(fundo, png)
    for chave in fundos():
        if forcar_fundo or xfconf("-c", "xfce4-desktop", "-p", chave).startswith(PASTA + "/fundo-"):
            xfconf("-c", "xfce4-desktop", "-p", chave, "-n", "-t", "string", "-s", fundo)
    for velho in glob.glob(PASTA + "/fundo-*.png"):
        if velho != fundo:
            os.remove(velho)
    # 3. programas e pastas: a cor que a pessoa escolheu para eles, ou a variante do Mint-Y mais parecida com a da barra
    ajustes = dict(ler_ajustes(), **(partes or {}))
    fim = {parte: "-" + (variante_mint(cor) if ajustes[parte] is None else ajustes[parte]) for parte in ("programas", "pastas")}
    tema = ("Mint-Y" + ("" if claro else "-Dark") + fim["programas"]).rstrip("-")
    if tema_existe(tema, "themes"):
        pinta = carregar_extra("tema")
        if pinta:  # o Mint só colore os detalhes: o fundo das janelas quem colore é o tema.py
            tema = pinta.montar(tema, next((tom for _, tom, nome in CORES_JANELAS if nome == ajustes["programas"]), cor), claro)
        xfconf("-c", "xsettings", "-p", "/Net/ThemeName", "-n", "-t", "string", "-s", tema)
        xfconf("-c", "xfwm4", "-p", "/general/theme", "-n", "-t", "string", "-s", tema)
    pastas = ("Mint-Y" + fim["pastas"]).rstrip("-")
    if tema_existe(pastas, "icons"):
        xfconf("-c", "xsettings", "-p", "/Net/IconThemeName", "-n", "-t", "string", "-s", pastas)
    # 4. tela de bloqueio, se foi instalada (foto escolhida por ela fica)
    if forcar_fundo:
        ajustes["foto_bloqueio"] = False
    if os.access(BLOQUEIO, os.W_OK):
        try:
            if not ajustes.get("foto_bloqueio") or not os.path.exists(BLOQUEIO + "/fundo.png"):
                gravar(BLOQUEIO + "/fundo.png", png)
            gravar(BLOQUEIO + "/cor.css", "".join(
                "@define-color kit_%s %s;\n" % (n, tons[n])
                for n in ("destaque", "destaque2", "painel", "borda", "texto", "texto2", "barra", "bloco")))
        except OSError:
            pass
    mudou = bool(ajustes["claro"]) != bool(claro)
    ajustes.update(cor=cor.lower(), claro=bool(claro))
    gravar(AJUSTES, json.dumps(ajustes))
    # 5. os desenhos do LibreOffice não acompanham as janelas sozinhos. Com ele aberto, fica para a próxima vez que ela entrar
    if mudou and os.path.exists(PASTA + "/escritorio.py") and subprocess.run([sys.executable, "-I", PASTA + "/escritorio.py"]).returncode:
        gravar(PASTA + "/falta-escritorio", "")


def fundos():
    """Onde o Xfce guarda o fundo de cada tela: as que ele já conhece e as que estão ligadas agora."""
    chaves = {c for c in xfconf("-c", "xfce4-desktop", "-l").splitlines() if c.endswith("/last-image")}
    tela = Gdk.Display.get_default()
    return chaves | {"/backdrop/screen0/monitor%s/workspace0/last-image" % tela.get_monitor(n).get_model()
                     for n in range(tela.get_n_monitors() if tela else 0)}


def foto_de_fundo():
    """O caminho da foto que a pessoa pôs no fundo, ou "" se são as ondas do kit."""
    usadas = {xfconf("-c", "xfce4-desktop", "-p", chave) for chave in fundos()} - {""}
    return next((foto for foto in sorted(usadas) if not foto.startswith(PASTA + "/fundo-")), "")


def cor_da_foto(caminho):
    """A cor que mais chama atenção numa foto. Cinza, preto e branco não contam; sem mais nada, vale o grafite."""
    foto = GdkPixbuf.Pixbuf.new_from_file_at_scale(caminho, 64, 64, True)
    pontos, linha, canais = foto.get_pixels(), foto.get_rowstride(), foto.get_n_channels()
    faixas = [[0, 0, 0] for _ in range(24)]  # a roda das cores em 24 pedaços: peso, matiz e força somados
    for y in range(foto.get_height()):
        for x in range(y * linha, y * linha + foto.get_width() * canais, canais):
            matiz, luz, forca = colorsys.rgb_to_hls(*(ponto / 255 for ponto in pontos[x:x + 3]))
            peso = forca * (1 - abs(2 * luz - 1))
            if peso > 0.1:
                faixa = faixas[int(matiz * 24) % 24]
                for n, valor in enumerate((peso, peso * (matiz % 1), peso * forca)):
                    faixa[n] += valor
    peso, matiz, forca = max(faixas)
    if peso < 0.01 * foto.get_width() * foto.get_height():
        return CORES[-1][1]
    return sem_oliva(para_hex(colorsys.hls_to_rgb(matiz / peso, 0.46, min(0.75, max(0.42, 1.25 * forca / peso)))))


def tamanho_da_tela():
    tela = Gdk.Display.get_default()
    monitor = tela and (tela.get_primary_monitor() or tela.get_monitor(0))
    if not monitor:
        return 1366, 768
    area, escala = monitor.get_geometry(), monitor.get_scale_factor()
    return area.width * escala, area.height * escala


def ajustar_foto(origem, largura, altura, inteira=False):
    """Abre a foto, corrige a rotação do celular, enche o tamanho pedido e corta o que sobra. inteira: a que perderia mais de
    um terço (foto em pé, por exemplo) aparece toda, no meio, com ela mesma borrada em volta."""
    _, larg, alt = GdkPixbuf.Pixbuf.get_file_info(origem)
    if larg > 0 and alt > 0:  # já abre pequena: foto de celular inteira gastaria memória demais
        lado = 2 * max(largura, altura)
        fator = min(1, lado / max(larg, alt))
        foto = GdkPixbuf.Pixbuf.new_from_file_at_scale(origem, max(1, int(larg * fator)), max(1, int(alt * fator)), True)
    else:
        foto = GdkPixbuf.Pixbuf.new_from_file(origem)
    foto = foto.apply_embedded_orientation() or foto
    larg, alt, liso = foto.get_width(), foto.get_height(), GdkPixbuf.InterpType.BILINEAR
    fator, caber = max(largura / larg, altura / alt), min(largura / larg, altura / alt)
    final = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, largura, altura)
    final.fill(0xffffffff)  # parte transparente da foto vira branco
    foto.composite(final, 0, 0, largura, altura, (largura - larg * fator) / 2,
                   (altura - alt * fator) * (0.5 if larg >= alt else 0.3), fator, fator, liso, 255)  # em pé, o rosto fica mais no alto
    if inteira and caber < fator * 2 / 3:
        for lado in (96, 24, 96):  # borrar = encolher muito e esticar
            final = final.scale_simple(max(1, lado * largura // altura), lado, liso)
        final = final.scale_simple(largura, altura, liso)
        sombra = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, largura, altura)
        sombra.fill(0x00000050)  # a volta mais escura faz a foto aparecer
        sombra.composite(final, 0, 0, largura, altura, 0, 0, 1, 1, GdkPixbuf.InterpType.NEAREST, 255)
        dela, delas = min(largura, round(larg * caber)), min(altura, round(alt * caber))
        x, y = (largura - dela) // 2, (altura - delas) // 2
        foto.composite(final, x, y, dela, delas, x, y, caber, caber, liso, 255)
    return final


def usar_foto(destino, origem):
    """destino: fundo, bloqueio ou perfil."""
    if destino == "perfil":
        foto = ajustar_foto(origem, 256, 256)
        rosto = os.path.expanduser("~/.face")
        gravar(rosto, foto.save_to_bufferv("png", [], [])[1])
        conta("SetIconFile", rosto)
        return
    foto = ajustar_foto(origem, *tamanho_da_tela(), inteira=True)
    ajustes = ler_ajustes()
    if destino == "bloqueio":
        gravar(BLOQUEIO + "/fundo.png", foto.save_to_bufferv("png", [], [])[1])
        ajustes["foto_bloqueio"] = True
    else:
        novo = os.path.join(PASTA, "foto-%d.jpg" % time.time())  # nome novo, senão o Xfce não percebe a troca
        gravar(novo, foto.save_to_bufferv("jpeg", ["quality"], ["92"])[1])
        antes = foto_de_fundo()
        for chave in fundos():
            xfconf("-c", "xfce4-desktop", "-p", chave, "-n", "-t", "string", "-s", novo)
        for velha in glob.glob(PASTA + "/foto-*.jpg"):
            if velha not in (novo, antes):  # a de antes fica, para o Desfazer
                os.remove(velha)
    gravar(AJUSTES, json.dumps(ajustes))


def tirar_perfil():
    """A foto vai para a pasta de removidos e o sistema volta a mostrar o desenho dele."""
    rosto = os.path.expanduser("~/.face")
    if os.path.exists(rosto):
        os.makedirs(PASTA + "/guardado", exist_ok=True)
        shutil.move(rosto, PASTA + "/guardado/foto-de-perfil.png")
    conta("SetIconFile", "")


def conta(metodo, valor):
    """O sistema deixa cada pessoa trocar a própria foto, sem senha de administrador. Se ele não responder, vale o ~/.face."""
    with contextlib.suppress(GLib.Error):
        Gio.bus_get_sync(Gio.BusType.SYSTEM, None).call_sync(
            "org.freedesktop.Accounts", "/org/freedesktop/Accounts/User%d" % os.getuid(), "org.freedesktop.Accounts.User",
            metodo, GLib.Variant("(s)", (valor,)), None, Gio.DBusCallFlags.NONE, 5000, None)


def escolher_foto(janela, titulo):
    """A janela de escolher foto, com a foto do lado. Devolve o caminho, ou None se ela desistiu."""
    caixa = Gtk.FileChooserDialog(title=titulo, transient_for=janela, modal=True, action=Gtk.FileChooserAction.OPEN)
    caixa.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Usar esta foto", Gtk.ResponseType.OK)
    caixa.set_default_response(Gtk.ResponseType.OK)
    # o GTK abre esta janela mais alta que a tela do notebook: encolhe e centraliza
    limite = Gdk.Geometry()
    limite.min_width, limite.min_height, limite.max_width, limite.max_height = 560, 380, 900, 560
    caixa.set_geometry_hints(None, limite, Gdk.WindowHints.MIN_SIZE | Gdk.WindowHints.MAX_SIZE)
    filtro = Gtk.FileFilter()
    filtro.set_name("Fotos")
    filtro.add_pixbuf_formats()
    caixa.add_filter(filtro)
    imagens = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
    if imagens and os.path.isdir(imagens):
        caixa.set_current_folder(imagens)
    amostra = Gtk.Image()
    caixa.set_preview_widget(amostra)

    def mostrar(_):
        try:
            foto = GdkPixbuf.Pixbuf.new_from_file_at_scale(caixa.get_preview_filename() or "", 240, 240, True)
            amostra.set_from_pixbuf(foto.apply_embedded_orientation() or foto)
            caixa.set_preview_widget_active(True)
        except GLib.Error:
            caixa.set_preview_widget_active(False)

    caixa.connect("update-preview", mostrar)
    escolhida = caixa.get_filename() if caixa.run() == Gtk.ResponseType.OK else None
    caixa.destroy()
    return escolhida


def trocar_foto(janela, destino, escolhida):
    """destino: fundo, bloqueio ou perfil. Diz se trocou."""
    try:
        usar_foto(destino, escolhida)
        return True
    except (GLib.Error, OSError):
        aviso = Gtk.MessageDialog(transient_for=janela, modal=True, message_type=Gtk.MessageType.WARNING,
                                  buttons=Gtk.ButtonsType.OK, text="Não consegui usar essa foto.")
        aviso.format_secondary_text("O arquivo pode estar estragado, ou o HD está cheio. Tente outra.")
        aviso.run()
        aviso.destroy()
        return False


def escolher_cor(janela):
    """A janela de escolher qualquer cor. Devolve "#rrggbb", ou None se ela desistiu."""
    caixa = Gtk.ColorChooserDialog(title="Escolha a cor", transient_for=janela, modal=True, use_alpha=False)
    atual = Gdk.RGBA()
    atual.parse(ler_ajustes()["cor"])
    caixa.set_rgba(atual)
    escolhida = caixa.get_rgba() if caixa.run() == Gtk.ResponseType.OK else None
    nova = escolhida and sem_oliva(para_hex((escolhida.red, escolhida.green, escolhida.blue)))
    caixa.destroy()
    return nova


def comando_da_cor(ajustes, ondas=False):
    """Pintar tudo leva um instante, então é outro processo que faz."""
    return [sys.executable, os.path.abspath(__file__), "--cor", ajustes["cor"], "--painel"] \
        + ["--claro"] * bool(ajustes.get("claro")) + ["--fundo"] * bool(ondas) + ["--da-foto"] * bool(ajustes.get("da_foto")) \
        + [pedaco for parte in ("programas", "pastas") for pedaco in ("--" + parte, "igual" if ajustes[parte] is None else ajustes[parte])]


def area_livre():
    """O pedaço da tela que a barra e a dock deixam livre."""
    tela = Gdk.Display.get_default()
    return (tela.get_primary_monitor() or tela.get_monitor(0)).get_workarea()


def noite_ligada(texto):
    """texto: a resposta do xsct. None se ele não respondeu."""
    achou = re.search(r"temperature\s*~?\s*(\d+)", texto)
    return 1000 <= int(achou.group(1)) < 6000 if achou else None


def ler_brilho():
    """(pasta da tela, brilho de 0 a 100), ou (None, None) num computador sem esse ajuste."""
    telas = sorted(glob.glob("/sys/class/backlight/*"), key=lambda c: "intel" not in c)
    try:
        with open(telas[0] + "/max_brightness") as maximo, open(telas[0] + "/brightness") as atual:
            return telas[0], round(100 * int(atual.read()) / max(1, int(maximo.read())))
    except (IndexError, OSError, ValueError):
        return None, None


def por_brilho(tela, valor):
    with open(tela + "/max_brightness") as arq:
        valor = max(1, round(int(arq.read()) * valor / 100))
    # o próprio systemd deixa o usuário da sessão mudar o brilho, sem senha
    Gio.bus_get_sync(Gio.BusType.SYSTEM, None).call(
        "org.freedesktop.login1", "/org/freedesktop/login1/session/auto", "org.freedesktop.login1.Session", "SetBrightness",
        GLib.Variant("(ssu)", ("backlight", os.path.basename(tela), valor)), None, Gio.DBusCallFlags.NONE, 2000, None, None)


class Bloco(Gtk.ToggleButton):
    def __init__(self, icone, nome, ao_trocar):
        super().__init__()
        self.get_style_context().add_class("bloco")
        self.set_size_request(-1, 88)
        self._silencio = False
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        imagem = desenho(icone)
        imagem.set_halign(Gtk.Align.START)
        caixa.pack_start(imagem, False, False, 0)
        self.estado = Gtk.Label(label="...", xalign=0, ellipsize=3)
        self.estado.get_style_context().add_class("estado")
        rotulo = Gtk.Label(label=nome, xalign=0)
        rotulo.get_style_context().add_class("nome")
        caixa.pack_end(self.estado, False, False, 0)
        caixa.pack_end(rotulo, False, False, 0)
        self.add(caixa)
        self._ao_trocar = ao_trocar
        self.connect("toggled", self._trocou)

    def _trocou(self, _):
        if not self._silencio:
            self._ao_trocar(self.get_active())

    def mostrar(self, ligado, texto):
        self._silencio = True
        self.set_active(bool(ligado))
        self._silencio = False
        self.estado.set_text(texto)


def carregar_extra(nome):
    """Páginas que moram em arquivos ao lado deste. Se faltar ou der erro, abre sem ela."""
    caminho = os.path.join(AO_LADO, nome + ".py")
    if not os.path.exists(caminho):
        return None
    try:
        guia = importlib.util.spec_from_file_location(nome, caminho)
        modulo = importlib.util.module_from_spec(guia)
        guia.loader.exec_module(modulo)
        return modulo
    except Exception as erro:  # noqa: BLE001
        print("Página %s não abriu: %s" % (nome, erro), file=sys.stderr)
        return None


class Central(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Central rápida")
        self.nucleo = sys.modules[__name__]
        self.fechou_em = 0
        self.velha = False
        self._espera_som = 0
        self._espera_brilho = 0
        self._mexendo = False
        self._passou_em = 0  # quando abriu sozinha, com o mouse em cima do botão; 0 = foi aberta por clique
        self.get_style_context().add_class("central")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual and self.get_screen().is_composited():
            self.set_visual(visual)
        self.connect("focus-out-event", self._perdeu_o_foco)
        self.connect("button-press-event", lambda *_: self._usou())
        self.connect("key-press-event", self._tecla)
        self.connect("delete-event", lambda *_: self.esconder() or True)

        self.connect("map-event", lambda *_: self.posicionar())
        self.segurar = False
        self.paginas = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE, vhomogeneous=False)
        self.paginas.connect("notify::visible-child", lambda *_: self.posicionar())  # cada página tem uma altura
        self.rolo = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True)
        self.rolo.add(self.paginas)
        self.caixa = Gtk.Box()
        self.caixa.get_style_context().add_class("central-caixa")
        self.caixa.pack_start(self.rolo, True, True, 0)
        self.add(self.caixa)
        self._dois_cliques()
        fora = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.paginas.add_named(fora, "inicio")

        grade = Gtk.Grid(column_spacing=10, row_spacing=10, column_homogeneous=True)
        self.wifi = Bloco("wifi", "Wi-Fi", self.trocar_wifi)
        self.estudo = Bloco("estudo", "Modo estudo", self.trocar_estudo)
        self.noite = Bloco("noite", "Luz noturna", self.trocar_noite)
        self.cpu = Bloco("cpu", "Desempenho", self.trocar_cpu)
        for i, bloco in enumerate((self.wifi, self.estudo, self.noite, self.cpu)):
            grade.attach(bloco, i % 2, i // 2, 1, 1)
        fora.pack_start(grade, False, False, 0)

        controles = Gtk.Grid(column_spacing=12, row_spacing=4)
        controles.get_style_context().add_class("controles")
        self.som = self._controle(controles, 0, "Som", 0, self._mudou_som)
        self.brilho = self._controle(controles, 1, "Brilho", 5, self._mudou_brilho)
        fora.pack_start(controles, False, False, 0)

        self.atualizar, self.linha_atualizar = carregar_extra("atualizar"), None
        lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        ajustes = [sys.executable, "-I", AO_LADO + "/ligeiro.py", AO_LADO + "/configuracoes.py"]
        for nome, dica, comando in (
            ("Configurações", "Tudo num lugar só", ajustes),
            ("Cores e aparência", "Do seu jeito", ajustes + ["Personalização"]),
            ("Barra e dock", "Posição e tamanho", ajustes + ["Barra e dock"]),
            ("Segurança", "Está tudo certo?", ajustes + ["Segurança"]),
            ("Atualizações", "Novidades", self.atualizar and (lambda: self.paginas.set_visible_child_name("atualizar"))),
            ("Tirar print", "Print", primeiro(["xfce4-screenshooter"])),
            ("Fechar programa travado", "Ctrl + Alt + Del", ajustes + ["Fechar programa travado"]),
        ):
            if comando:
                linha = self._linha(nome, dica, comando)
                lista.pack_start(linha, False, False, 0)
                if nome == "Atualizações":
                    self.linha_atualizar = linha
        fora.pack_start(lista, False, False, 0)
        normal = Gtk.Box(spacing=8, homogeneous=True)
        for nome, acao in (
            ("Bloquear", lambda *_: (self.esconder(), abrir(["xflock4"]))),
            ("Suspender", lambda *_: (self.esconder(), abrir(["xfce4-session-logout", "--suspend"]))),
            ("Reiniciar", lambda *_: self.perguntar("--reboot")),
            ("Desligar", lambda *_: self.perguntar("--halt")),
        ):
            normal.pack_start(self._botao(nome, acao), True, True, 0)
        fora.pack_start(normal, False, False, 0)
        self.paginas.add_named(self._pagina_energia(), "energia")
        if self.atualizar:
            self.paginas.add_named(self.atualizar.pagina(self, lambda: self.paginas.set_visible_child_name("inicio")), "atualizar")
        self.caixa.show_all()

    # ---------- montagem ----------
    def _dois_cliques(self):
        """Quem clica duas vezes em "Voltar" não pode acertar, no segundo clique, o que apareceu embaixo do mouse."""
        gesto = Gtk.GestureMultiPress(widget=self.rolo, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        antes = {"pagina": None}

        def apertou(gesto, vezes, *_):
            if vezes == 1:
                antes["pagina"] = self.paginas.get_visible_child_name()
            elif antes["pagina"] != self.paginas.get_visible_child_name():
                gesto.set_state(Gtk.EventSequenceState.CLAIMED)

        gesto.connect("pressed", apertou)
        self._gesto = gesto  # sem guardar, o Python joga fora

    def _controle(self, grade, linha, nome, minimo, ao_mudar):
        rotulo = Gtk.Label(label=nome, xalign=0)
        rotulo.set_size_request(50, -1)
        escala = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, minimo, 100, 5)
        escala.set_value_pos(Gtk.PositionType.RIGHT)
        escala.connect("format-value", lambda _, agora: "%d%%" % agora)
        escala.set_hexpand(True)
        rotulo.set_mnemonic_widget(escala)
        escala.get_accessible().set_name(nome)
        escala.connect("value-changed", ao_mudar)
        grade.attach(rotulo, 0, linha, 1, 1)
        grade.attach(escala, 1, linha, 1, 1)
        escala.rotulo = rotulo
        return escala

    def _linha(self, nome, dica, comando):
        botao = Gtk.Button()
        botao.get_style_context().add_class("linha")
        caixa = Gtk.Box(spacing=8)
        caixa.pack_start(Gtk.Label(label=nome, xalign=0), True, True, 0)
        texto = Gtk.Label(label=dica)
        texto.get_style_context().add_class("dica")
        caixa.pack_end(texto, False, False, 0)
        botao.add(caixa)
        botao.dica = texto

        def clicou(_):
            if callable(comando):
                comando()
                return
            self.esconder()
            GLib.timeout_add(250, lambda: abrir(comando) and False)

        botao.connect("clicked", clicou)
        return botao

    def _pagina_energia(self):
        """Reiniciar ou desligar. Com versão nova do kit, oferece atualizar antes, como o Windows."""
        pagina = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.pergunta = Gtk.Label(xalign=0)
        self.pergunta.get_style_context().add_class("titulo")
        self.novidade = Gtk.Label(label="Tem novidade para o notebook. Atualizar leva cerca de um minuto a mais.", xalign=0,
                                  wrap=True, max_width_chars=40, no_show_all=True)
        self.novidade.get_style_context().add_class("dica")
        self.atualizar_antes = self._botao("", lambda *_: self.atualizar.atualizar_e_sair(self, self.saida))
        self.atualizar_antes.set_no_show_all(True)
        self.atualizar_antes.get_style_context().add_class("principal")
        self.sair_agora = self._botao("", lambda *_: (self.esconder(), abrir(["xfce4-session-logout", self.saida])))
        self.sair_agora.get_style_context().add_class("confirma")
        for peca in (self.pergunta, self.novidade, self.atualizar_antes, self.sair_agora,
                     self._botao("Cancelar", lambda *_: self.esconder())):
            pagina.pack_start(peca, False, False, 0)
        return pagina

    def perguntar(self, saida):
        self.saida, verbo = saida, {"--reboot": "reiniciar", "--halt": "desligar"}[saida]
        tem = bool(self.atualizar) and self.atualizar.situacao()["estado"] in ("nova", "falta-senha")
        self.pergunta.set_text("Quer %s o notebook?" % verbo)
        self.atualizar_antes.set_label("Atualizar e " + verbo)
        self.sair_agora.set_label(verbo.capitalize() + (" sem atualizar" if tem else " agora"))
        for peca in (self.novidade, self.atualizar_antes):
            peca.set_visible(tem)
        self.paginas.set_visible_child_name("energia")
        (self.atualizar_antes if tem else self.sair_agora).grab_focus()

    def _botao(self, nome, acao):
        botao = Gtk.Button(label=nome)
        botao.get_style_context().add_class("energia")
        botao.connect("clicked", acao)
        return botao

    def _soltar(self):
        self.segurar = False
        if self.get_visible():
            self.present_with_time(Gdk.CURRENT_TIME)
        return False

    # ---------- abrir e fechar ----------
    def _tecla(self, _, evento):
        self._usou()
        if evento.keyval == Gdk.KEY_Escape:
            self.esconder()
            return True
        return False

    def _perdeu_o_foco(self, *_):
        """Fecha quando ela vai para outro lugar. As teclas de volume, de brilho e Print também tiram o foco, mas só enquanto estão
        apertadas, e a janela ativa continua sendo esta: aí é só ler o som e o brilho de novo."""
        def conferir():
            if not self.get_visible():
                return False
            if self.has_toplevel_focus():
                self.ler_som()
                self.ler_brilho()
            elif self.get_screen().get_active_window() == self.get_window():
                return True
            elif not self._passou_em:  # aberta pelo mouse, quem fecha é ele
                self.esconder()
            return False

        GLib.timeout_add(80, conferir)

    def esconder(self):
        if self.get_visible() and not self.segurar:
            self.fechou_em = GLib.get_monotonic_time()
            self.hide()
            if self.velha:  # o kit foi atualizado: a próxima abertura já carrega a versão nova
                GLib.timeout_add(600, self.get_application().quit)  # dá tempo de abrir o programa em que ela clicou
            else:
                self.get_application().agendar_saida()
        return False

    def alternar(self, saida=None):
        """saida: --reboot ou --halt abre direto na pergunta (é o botão do menu Iniciar)."""
        if self.get_visible() and not saida:
            if self._passou_em:  # abriu com o mouse em cima do botão: o primeiro clique só prende ela aberta
                self._usou()
                self.present_with_time(Gdk.CURRENT_TIME)
            else:
                self.esconder()
            return
        # o clique no botão da barra já fecha a janela por perda de foco: não reabrir
        if not saida and GLib.get_monotonic_time() - self.fechou_em < 350000:
            return
        if self.segurar:  # no meio de uma atualização: continua mostrando ela, sem oferecer para desligar
            self.present_with_time(Gdk.CURRENT_TIME)
            return
        self.get_application().usar_paleta(ler_ajustes()["cor"])  # a cor e as letras podem ter mudado em Configurações
        self.caixa.set_size_request(round(LARGURA * letras()), -1)
        self.paginas.set_visible_child_name("inicio")
        if saida:
            self.perguntar(saida)
        self.posicionar()
        self.show()
        self.present_with_time(Gdk.CURRENT_TIME)
        if not saida:
            self.wifi.grab_focus()
        self.ler_tudo()

    # ---------- abrir com o mouse em cima do botão (quem percebe o mouse é o ao-passar.py) ----------
    def passar(self):
        if self.get_visible() or self.segurar:
            return
        self.fechou_em = 0
        self.alternar()
        self._passou_em, fora = GLib.get_monotonic_time(), {"desde": 0}

        def ficar_de_olho():
            """Fecha quando o mouse vai embora. Se a pessoa clicar ou digitar, passa a fechar do jeito normal."""
            if not self._passou_em or not self.get_visible():
                self._passou_em = 0
                return False
            _, x, y = Gdk.Display.get_default().get_default_seat().get_pointer().get_position()
            (jx, jy), (_, alt) = self.get_position(), self.get_size()
            if self.segurar or jx - 25 <= x and jy - 60 <= y <= jy + alt + 60:
                fora["desde"] = 0
                return True
            agora = GLib.get_monotonic_time()
            fora["desde"] = fora["desde"] or agora
            if agora - fora["desde"] > 600000:
                self._passou_em = 0
                self.esconder()
            return bool(self._passou_em)

        GLib.timeout_add(120, ficar_de_olho)

    def _usou(self):
        self._passou_em = 0
        return False

    def posicionar(self):
        """No canto do botão: logo abaixo da barra ou, com a barra embaixo, logo acima dela."""
        tela = Gdk.Display.get_default()
        monitor = tela.get_primary_monitor() or tela.get_monitor(0)
        area, inteira = monitor.get_workarea(), monitor.get_geometry()
        largura = self.get_preferred_width()[1]
        # quando não cabe (letras grandes), a página rola em vez de passar por cima da barra. 34 = as beiradas da caixa
        altura = min(area.height - 54, self.paginas.get_preferred_height_for_width(largura - 34)[1])
        self.rolo.set_min_content_height(-1)
        self.rolo.set_max_content_height(altura)
        self.rolo.set_min_content_height(altura)
        y = area.y + 10
        if ler_ajustes().get("posicao") in ("windows", "barra-embaixo"):
            y = area.y + area.height - altura - 44
            if area.height == inteira.height:  # barra que se esconde não reserva lugar
                y -= 56
        self.move(area.x + area.width - largura - 10, max(area.y, y))
        return False

    # ---------- leitura ----------
    def ler_tudo(self):
        self.ler_wifi()
        rodar(["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb"], self._leu_estudo)
        rodar(["xsct"], self._leu_noite)
        self.ler_cpu()
        self.ler_som()
        self.ler_brilho()
        if self.linha_atualizar:
            self.atualizar.avisar(self, self.linha_atualizar)

    def ler_wifi(self, ate="", vezes=0):
        """ate: o estado que a pessoa pediu. Entrar na rede leva uns segundos: olha de novo, até "vezes" vezes, se ainda não chegou nele."""
        def leu(ok, texto):
            estado, nome = "", ""
            for linha in texto.splitlines():
                partes = linha.split(":")
                if partes[0] == "wifi":
                    estado, nome = partes[1], ":".join(partes[2:]).replace("\\", "")
                    break
            if not ok or not estado:
                self.wifi.set_sensitive(False)
                self.wifi.mostrar(False, "Não encontrado")
                return
            self.wifi.set_sensitive(True)
            if vezes and not estado.startswith(ate):
                GLib.timeout_add(1000, lambda: self.ler_wifi(ate, vezes - 1) and False)
                if "unavailable" in (ate, estado):  # ainda está desligando, ou ligando
                    return
            if estado == "unavailable":
                self.wifi.mostrar(False, "Desligado")
            elif estado.startswith("connected"):
                self.wifi.mostrar(True, nome or "Conectado")
            elif estado.startswith("connecting"):
                self.wifi.mostrar(True, "Conectando...")
            else:
                self.wifi.mostrar(True, "Sem conexão")

        rodar(["nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "device"], leu)

    def _leu_estudo(self, ok, texto):
        ligado = ok and texto == "true"
        self.estudo.mostrar(ligado, "Avisos em silêncio" if ligado else "Avisos ligados")

    def _leu_noite(self, ok, texto):
        ligada = noite_ligada(texto)
        self.noite.set_sensitive(ligada is not None)
        self.noite.mostrar(ligada, "Falta instalar o xsct" if ligada is None else "Tela mais quente" if ligada else "Desligada")

    def ler_cpu(self):
        try:
            with open("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor") as arq:
                maximo = arq.read().strip() == "performance"
        except OSError:
            maximo = None
        pode = maximo is not None and os.path.exists(MODO_CPU)
        self.cpu.set_sensitive(pode)
        self.cpu.mostrar(maximo, "Não disponível" if maximo is None else "Máximo" if maximo else "Economia")

    def ler_som(self):
        rodar(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], self._leu_som)

    def _leu_som(self, ok, texto):
        achou = re.search(r"(\d+)%", texto)
        self._mexendo = True
        for peca in (self.som, self.som.rotulo):
            peca.set_sensitive(bool(achou))
        if achou:
            self.som.set_value(min(100, int(achou.group(1))))
        self._mexendo = False

    def ler_brilho(self):
        self.tela, valor = ler_brilho()
        for peca in (self.brilho, self.brilho.rotulo):
            peca.set_visible(bool(self.tela))
        self._mexendo = True
        self.brilho.set_value(valor or 100)
        self._mexendo = False

    # ---------- ações ----------
    def trocar_wifi(self, ligar):
        self.wifi.estado.set_text("Ligando..." if ligar else "Desligando...")
        ate = "connected" if ligar else "unavailable"
        rodar(["nmcli", "radio", "wifi", "on" if ligar else "off"], lambda *_: GLib.timeout_add(800, lambda: self.ler_wifi(ate, 15) and False))

    def trocar_estudo(self, ligar):
        rodar(["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb", "-n", "-t", "bool",
               "-s", "true" if ligar else "false"],
              lambda *_: rodar(["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb"], self._leu_estudo))

    def trocar_noite(self, ligar):
        rodar(["xsct", NOITE if ligar else DIA], lambda *_: rodar(["xsct"], self._leu_noite))

    def trocar_cpu(self, ligar):
        rodar(["sudo", "-n", MODO_CPU, "maximo" if ligar else "economia"], lambda *_: self.ler_cpu())

    def _mudou_som(self, escala):
        if self._mexendo or self._espera_som:
            return

        def aplicar():
            self._espera_som = 0
            rodar(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "%d%%" % escala.get_value()])
            return False

        self._espera_som = GLib.timeout_add(80, aplicar)

    def _mudou_brilho(self, escala):
        if self._mexendo or self._espera_brilho or not self.tela:
            return

        def aplicar():
            self._espera_brilho = 0
            por_brilho(self.tela, escala.get_value())
            return False

        self._espera_brilho = GLib.timeout_add(80, aplicar)


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.janela = None
        self._saida = 0

    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.estilo = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.estilo, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.usar_paleta(ler_ajustes()["cor"])
        for nome in ("reiniciar", "desligar"):
            acao = Gio.SimpleAction.new(nome, None)
            acao.connect("activate", lambda _, __, saida: self.do_activate(saida), {"reiniciar": "--reboot", "desligar": "--halt"}[nome])
            self.add_action(acao)
        acao = Gio.SimpleAction.new("passar", None)
        acao.connect("activate", lambda *_: self.do_activate(passar=True))
        self.add_action(acao)

    def usar_paleta(self, cor):
        self.estilo.load_from_data(pintar(CSS, paleta(cor)).encode())

    def do_activate(self, saida=None, passar=False):
        if self._saida:
            GLib.source_remove(self._saida)
            self._saida = 0
        if not self.janela:
            self.janela = Central(self)
        if passar:
            self.janela.passar()
        else:
            self.janela.alternar(saida)

    def agendar_saida(self):
        if not self._saida:
            self._saida = GLib.timeout_add_seconds(60 * MINUTOS_NA_MEMORIA, self.quit)


def provar():
    """Monta tudo sem mostrar nada. O atualizador usa antes de trocar de versão: se algo não abre, ele não troca."""
    aplicativo = Gtk.Application(flags=Gio.ApplicationFlags.NON_UNIQUE)
    aplicativo.register(None)
    posicao = carregar_extra("posicao")
    folhas = [CSS] + [CSS_XFCE + posicao.folha(modo, estilo) for modo in posicao.MODOS for estilo in posicao.ESTILOS]
    for _, cor, *_ in CORES:
        for folha in folhas:
            Gtk.CssProvider().load_from_data(pintar(folha, paleta(cor)).encode())
    if not Central(aplicativo).atualizar:
        print("Não abriu: atualizar")
        return 1
    return any(subprocess.run([sys.executable, "%s/%s.py" % (AO_LADO, nome), "--provar"], check=False).returncode for nome in ("configuracoes", "procurar"))


def principal(args):
    if "--provar" in args:
        return provar()
    if "--cor" not in args:
        return App().run(sys.argv)
    cor = args[args.index("--cor") + 1]
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", cor):
        print("Use uma cor assim: #2b69d9")
        return 1
    partes = {nome: None if args[args.index("--" + nome) + 1] == "igual" else args[args.index("--" + nome) + 1]
              for nome in ("programas", "pastas") if "--" + nome in args}
    partes["da_foto"] = "--da-foto" in args
    posicao = carregar_extra("posicao")
    with posicao.uma_por_vez() if posicao else contextlib.nullcontext():  # cor e posição mexem na mesma barra
        aplicar_cor(cor, "--claro" in args, "--fundo" in args, *tamanho_da_tela(), partes)
        if posicao and "--painel" in args:
            posicao.religar()
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
