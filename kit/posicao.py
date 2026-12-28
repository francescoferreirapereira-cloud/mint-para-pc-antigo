#!/usr/bin/env python3
"""Barra e dock: onde ficam, de que tamanho e se somem sozinhas.

É o único lugar onde os painéis do Xfce são configurados. Quem mostra as escolhas
para ela é a página "Barra e dock" do configuracoes.py. Pela linha de comando:
  posicao.py --aplicar MODO [--tamanho 1 a 7] [--esconder nao|sim|sempre] [--barra flutuando|transparente|cheia]
  posicao.py --montar    (montar-visual.sh) refaz tudo de fábrica, na posição que a pessoa tiver escolhido
  posicao.py --atualizar (montar-visual.sh --atualizar) só acrescenta o que falta, sem mexer no que a pessoa mudou
Modos: embaixo, esquerda, direita, barra-embaixo, windows.

A barra é feita de três painéis encostados (1 esquerda, 3 meio, 4 direita). Assim o
relógio fica no centro exato da tela, não importa quantos ícones existam na direita.
A dock é o painel 2. No modo windows existe um painel só, o 1.
"""
import argparse
import contextlib
import fcntl
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import time

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

PASTA = os.path.expanduser("~/.local/share/kit-visual")
APPS = os.path.expanduser("~/.local/share/applications")
PAINEL = os.path.expanduser("~/.config/xfce4/panel")
CENTRAL = "br.kit.CentralRapida.desktop"

# modo: nome na página, lado da barra, lado da dock (None: os programas moram na barra)
MODOS = {
    "embaixo": ("Embaixo", "cima", "baixo"),
    "esquerda": ("Esquerda", "cima", "esquerda"),
    "direita": ("Direita", "cima", "direita"),
    "barra-embaixo": ("Em cima", "baixo", "cima"),
    "windows": ("Igual ao Windows", "baixo", None),
}
# do menor ao maior: ícone da dock, ícone dos programas no modo windows, altura da barra no modo windows
TAMANHOS = {1: (38, 26, 42), 2: (42, 28, 44), 3: (46, 30, 46), 4: (50, 32, 48), 5: (54, 35, 51), 6: (58, 37, 53), 7: (62, 40, 56)}
TAMANHO_ANTIGO = {"pequeno": 1, "medio": 4, "grande": 7}  # até a versão 3 eram só três
ALTURA_BARRA = 40
LINHA_DO_X = 52  # com a janela cheia, a linha do título e dos botões de fechar, contada a partir da barra (com letras grandes também)

# número de encaixe do painel na tela: SnapPosition, em panel-window.c do xfce4-panel 4.20
BARRA = {"cima": (6, 9, 2), "baixo": (8, 10, 4)}  # esquerda, meio, direita
DOCK = {"cima": 9, "baixo": 10, "esquerda": 8, "direita": 4}
ESCONDER = {"nao": 0, "sim": 1, "sempre": 2}  # 1 = some só quando a janela em uso precisa do lugar. As outras janelas ela não olha
ESTILOS = {"flutuando": "Flutuando", "transparente": "Transparente", "cheia": "Cheia"}  # só da barra fina; a do Windows é cheia
MARGEM = {"cima": "top", "baixo": "bottom", "esquerda": "left", "direita": "right"}
# itens: 1 menu, 2 espaço, 3 relógio, 5 bandeja, 6 som, 7 central, 8 bateria, 9 respiro do fim, 20 programas.
# 21 a 25 são espaços que só aparecem em alguns modos. O painel dá ao item novo o menor número livre, então
# eles ficam longe para não se misturar com o que a pessoa colocar.
DO_KIT = {1, 2, 3, 5, 6, 7, 8, 9, 20, 21, 22, 23, 24, 25}

# o menu pergunta pela central, que oferece "Atualizar e desligar". Se ela não abrir, ou se for uma versão antiga
# que não tem essa pergunta, vai pelo caminho comum
SAIR = "sh -c 'grep -qs \"def perguntar\" " + PASTA + "/central-rapida.py && gapplication action br.kit.CentralRapida %s || xfce4-session-logout %s'"
ARQUIVOS = "/usr/bin/python3 -I " + PASTA + "/ligeiro.py " + PASTA + "/procurar.py "
PROCURAR = (  # nome, letra, comando. As três com letra o menu só mostra quando nenhum programa combina com o que a pessoa digitou
    ("Procurar na internet", "?", "exo-open --launch WebBrowser https://www.google.com/search?q=%u"),
    ("Procurar nos meus arquivos", "!a", ARQUIVOS + "%u"),
    ("Procurar no YouTube", "!y", "exo-open --launch WebBrowser https://www.youtube.com/results?search_query=%u"),
    # O menu também combina letras soltas, e "aula" achava só a Calculadora. Com estas palavras os arquivos vêm primeiro
    ("Procurar nos meus arquivos", r"(?i)^(trabalho|curr[ií]culo|reda[cç](ão|ao|õe|oe)|carta|escola|aula|projeto|livro|recibo|agenda|f[eé]rias)s?\s*$",
     ARQUIVOS + r'"\0"'),
)
FIXOS_MENU = ("firefox thunar kit-word-online kit-powerpoint-online kit-youtube-site libreoffice-writer libreoffice-impress "
              "libreoffice-calc org.gnome.Calculator mintinstall xfce4-screenshooter xfce-settings-manager kit-procurar").split()
FIXOS_DOCK = "firefox thunar kit-powerpoint-online kit-word-online kit-youtube-site mintinstall kit-lixeira".split()

MENU = {96: (810, 600), 110: (860, 650), 124: (940, 696)}  # tamanho das letras: largura e altura em que cabem 4 linhas de 4 fixados

CSS = """/* escrito por posicao.py a cada mudança de posição: não edite aqui */
#whiskermenu-1 button { padding: 0 12px; }
#whiskermenu-1 label, #clock-3 label { font-weight: 600; }
#systray-5 * { color: {texto}; }
#docklike-plugin button, #docklike-plugin button:hover { margin: 0; border-radius: 14px; background-color: transparent; }
#docklike-plugin button:hover { background-color: {bloco}; }
/* cantos redondos na miniatura e no menu */
.xfce-docklike-window .menu_item { border-radius: 13px; }
.xfce-docklike-window .menu_item label { font-size: 10px; font-weight: normal; }
#whiskermenu-window > frame, #whiskermenu-window > stack > frame { border-radius: 18px; }
/* "Não foram encontradas aplicações" parecia dizer que o arquivo não existe: ficam só as três procuras */
#whiskermenu-window infobar, #whiskermenu-window infobar * { opacity: 0; font-size: 1px; min-height: 0; margin: 0; padding: 0; border: none; }
/* calendário do relógio */
calendar { background-color: {painel}; color: {texto}; border-color: {borda}; }
calendar.header, calendar.button { background-color: {painel}; color: {texto}; border-color: {painel}; }
calendar.highlight { color: {texto2}; }
calendar:indeterminate { color: {trilho}; }
calendar:selected { background-color: {destaque}; color: #ffffff; border-radius: 6px; }
"""
# dock flutuante: o painel dela é transparente e só o miolo tem cor
CSS_DOCK = """#docklike-plugin { background-color: {barra}; border: 1px solid {borda}; border-radius: 22px; padding: %s; margin-%s: 10px; }
#docklike-plugin button { padding: 0; }
"""
# barra fina flutuando: três pedaços soltos, da cor da dock
CSS_FLUTUANDO = """#whiskermenu-1 button, #clock-3 button, #clock-3.button, #pulseaudio-6 button, #power-manager-plugin-8 button,
#launcher-7 button { background-color: {barra}; border: 1px solid {borda}; border-radius: 16px; margin: 4px 0; }
#whiskermenu-1 button { padding: 0 14px; margin-left: 10px; }
#clock-3 button, #clock-3.button { padding: 0 16px; }
/* bandeja, som, bateria e central formam um pedaço só. Margem na bandeja desalinha os ícones dela, então a ponta
   esquerda é um desenho por trás (a central pinta na cor escolhida) */
#systray-5 > box { min-width: 14px; background-image: url("file://PASTA/icones/bandeja.svg"), linear-gradient(to bottom, transparent 10%, {borda} 10%, {borda} 12.5%,
  {barra} 12.5%, {barra} 87.5%, {borda} 87.5%, {borda} 90%, transparent 90%);
  background-size: 18px 40px, 100% 40px; background-position: 0 0, 18px 0; background-repeat: no-repeat; }
#pulseaudio-6 button, #power-manager-plugin-8 button { border-left-width: 0; border-right-width: 0; border-radius: 0; padding: 0 5px; }
#launcher-7 button { border-left-width: 0; border-radius: 0 16px 16px 0; padding: 0 12px 0 6px; }
#whiskermenu-1 button:hover, #clock-3 button:hover, #pulseaudio-6 button:hover, #power-manager-plugin-8 button:hover,
#launcher-7 button:hover { background-color: {bloco}; }
"""
# transparente: a sombra é o que deixa ler as letras em cima de uma foto clara
# três sombras, uma mais larga que a outra: com uma só, as letras brancas sumiam em cima de uma foto clara
CSS_TRANSPARENTE = """#whiskermenu-1 label, #clock-3 label, #power-manager-plugin-8 label { text-shadow: SOMBRA; }
#whiskermenu-1 image, #systray-5 image, #pulseaudio-6 image, #power-manager-plugin-8 image, #launcher-7 image { -gtk-icon-shadow: SOMBRA; }
""".replace("SOMBRA", "0 0 2px rgba(0, 0, 0, .9), 0 0 5px rgba(0, 0, 0, .8), 0 0 10px rgba(0, 0, 0, .6)")
# escondida, ela deixa este risquinho na borda da tela: é por ali que ela volta
CSS_ESCONDIDA = """#XfcePanelWindowHidden { background-color: transparent; background-image: linear-gradient({destaque}, {destaque});
  background-size: %s; background-position: center; background-repeat: no-repeat; }
"""
CSS_WINDOWS = """#docklike-plugin { margin: 0 6px; }
#docklike-plugin button { padding: 0 7px; border-radius: 10px; }
"""


def folha(modo, estilo):
    """O estilo da barra e da dock neste lugar, ainda sem as cores (quem põe é o nucleo.pintar)."""
    lado = MODOS[modo][2]
    base = CSS + CSS_ESCONDIDA % ("3px 140px" if lado in ("esquerda", "direita") else "140px 3px")
    if not lado:
        return base + CSS_WINDOWS
    dock = CSS_DOCK % ("8px 10px" if lado in ("cima", "baixo") else "10px 8px", MARGEM[lado])
    return base + dock + {"flutuando": CSS_FLUTUANDO.replace("PASTA", PASTA), "transparente": CSS_TRANSPARENTE}.get(estilo, "")


# ---------- configuração do Xfce ----------
def U(numero):
    return GLib.Variant("u", numero)


def variante(valor):
    if isinstance(valor, GLib.Variant):
        return valor
    if isinstance(valor, (list, tuple)):
        return GLib.Variant("av", [variante(v) for v in valor])
    return GLib.Variant({bool: "b", int: "i", float: "d", str: "s"}[type(valor)], valor)


def dbus(nome, caminho, metodo, argumentos=None):
    return Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
        nome, caminho, nome, metodo, argumentos, None, Gio.DBusCallFlags.NONE, 10000, None).unpack()


def xfconf(metodo, tipos, *argumentos, canal="xfce4-panel"):
    """Direto pelo D-Bus: um xfconf-query por valor levaria segundos num notebook fraco."""
    return dbus("org.xfce.Xfconf", "/org/xfce/Xfconf", metodo, GLib.Variant("(s" + tipos + ")", (canal,) + argumentos))


def ler(base, canal="xfce4-panel"):
    try:
        return xfconf("GetAllProperties", "s", base, canal=canal)[0]
    except GLib.Error:  # ainda não existe
        return {}


def painel(numero, encaixe, itens, altura, cor, comprimento=0.0, icone=18, em_pe=False, esconder=False):
    """comprimento em % da tela; 0 = do tamanho do que tem dentro."""
    base = "/panels/panel-%d/" % numero
    return {base + chave: valor for chave, valor in {
        "position": "p=%d;x=0;y=0" % encaixe, "position-locked": True, "mode": U(int(em_pe)),
        "size": U(altura), "icon-size": U(icone), "length": comprimento or 1.0, "length-adjust": not comprimento,
        "autohide-behavior": U(int(esconder)), "enable-struts": True,  # veja ESCONDER
        "background-style": U(1), "background-rgba": cor, "plugin-ids": itens}.items()}


def paineis(modo, tamanho, esconder, cor, extras, altura_tela):
    """Quais painéis existem neste modo e onde fica cada um. Devolve também o tamanho do ícone dos programas."""
    _, lado, lado_dock = MODOS[modo]
    icone, icone_barra, altura = TAMANHOS[tamanho]
    esquerda, meio, direita = BARRA[lado]
    if not lado_dock:
        return [1], icone_barra, painel(1, esquerda, [1, 20, 2, *extras, 5, 6, 8, 3, 7, 9], altura, cor, 100.0, 20,
                                        esconder=esconder)
    config = painel(1, esquerda, [1], ALTURA_BARRA, cor, 34.0)
    config.update(painel(3, meio, [2, 3, 21], ALTURA_BARRA, cor, 34.0))
    config.update(painel(4, direita, [22, *extras, 5, 6, 8, 7, 9], ALTURA_BARRA, cor, 34.0))
    if lado_dock in ("esquerda", "direita"):
        # em pé ela mora numa faixa transparente, que segura o clique mesmo onde não há nada. Por isso a faixa começa embaixo da
        # barra e da linha do X da janela cheia: quem ia da dock, ou do canto da tela, para o X não conseguia fechar.
        # Ela vai até o fim da tela; com dois espaços embaixo e um em cima, a dock continua no meio
        icone = min(icone, 56)
        config.update(painel(2, DOCK[lado_dock], [23, 20, 24, 25], icone + 34, [0.0] * 4,
                             100.0 * (altura_tela - ALTURA_BARRA - LINHA_DO_X) / altura_tela, em_pe=True, esconder=esconder))
    else:
        config.update(painel(2, DOCK[lado_dock], [20], icone + 34, [0.0] * 4, esconder=esconder))
    return [1, 3, 4, 2], icone, config


def programas(nomes, fim):
    pastas = (APPS, "/usr/share/applications")
    return [nome + fim for nome in nomes if any(os.path.isfile("%s/%s.desktop" % (pasta, nome)) for pasta in pastas)]


def menu_das_letras(pontos=None):
    """O tamanho do menu para as letras de agora. Com um tamanho novo de letra, muda o menu também, a não ser que a pessoa tenha
    puxado a beirada dele: aí fica o dela."""
    if pontos is None:
        pontos = ler("/Xft", "xsettings").get("/Xft/DPI", 96)
        return MENU[min(MENU, key=lambda tem: abs(tem - pontos))]
    agora = tuple(ler("/plugins/plugin-1").get("/plugins/plugin-1/menu-" + lado) for lado in ("width", "height"))
    if agora in MENU.values():
        for lado, valor in zip(("width", "height"), MENU[pontos]):
            xfconf("SetProperty", "sv", "/plugins/plugin-1/menu-" + lado, variante(valor))


def itens():
    """O que mora na barra e na dock: número do item, tipo e opções."""
    menu = menu_das_letras()
    lista = {
        1: ("whiskermenu", {  # no jeito do menu Iniciar: busca em cima, fixados em grade, pessoa e desligar embaixo
            "button-title": " Menu", "show-button-icon": True, "button-icon": PASTA + "/icones/menu.svg",
            "menu-width": menu[0], "menu-height": menu[1], "menu-opacity": 99,  # com 100 os cantos ficam pretos
            "view-mode": 0, "launcher-icon-size": 3,
            "launcher-show-description": False, "default-category": 0, "position-profile-alternate": True,
            "position-search-alternate": False, "position-categories-alternate": True,  # nomes das categorias à esquerda
            "position-categories-horizontal": False, "category-show-name": True, "category-icon-size": 1,
            "recent-items-max": 12, "favorites-in-recent": True,  # sem isto "Usados recentemente" fica vazio para quem só usa os fixados
            "command-lockscreen": "xflock4", "command-suspend": "xfce4-session-logout --suspend",
            "command-restart": SAIR % ("reiniciar", "--reboot"), "command-shutdown": SAIR % ("desligar", "--halt"),
            "confirm-session-command": False,  # quem pergunta é a central
            "command-settings": "/usr/bin/python3 -I " + PASTA + "/ligeiro.py " + PASTA + "/configuracoes.py",
            "search-actions": len(PROCURAR),  # o que aparece quando a busca não acha programa. De fábrica abria um terminal
            **{"search-actions/action-%d/%s" % (n, chave): valor for n, (nome, letra, comando) in enumerate(PROCURAR)
               for chave, valor in (("name", nome), ("pattern", letra), ("command", comando), ("regex", len(letra) > 2))},
            "favorites": programas(FIXOS_MENU, ".desktop")}),
        2: ("separator", {"expand": True, "style": U(0)}),
        3: ("clock", {"mode": U(2), "tooltip-format": "", "digital-date-format": "%d/%m/%Y", "digital-date-font": "Sans 9"}),
        5: ("systray", {"icon-size": 18, "square-icons": True, "symbolic-icons": True}),  # o Wi-Fi branco como os outros, e não azul
        6: ("pulseaudio", {"enable-keyboard-shortcuts": True, "volume-max": U(100)}),  # de fábrica passa de 100 e não bate com a central
        7: ("launcher", {"items": [CENTRAL], "disable-tooltips": True}),  # o nome tampava a central
        8: ("power-manager-plugin", {}),
        9: ("separator", {"style": U(0)}),
        20: ("docklike", {}),
    }
    for espaco in (21, 22, 23, 24, 25):
        lista[espaco] = ("separator", {"expand": True, "style": U(0)})
    # Suspender fica na central: aqui a lua dele se confundia com a da Luz noturna
    for sim, comandos in ((True, "settings lockscreen restart shutdown"),
                          (False, "suspend switchuser logoutuser hibernate logout menueditor profile")):
        lista[1][1].update({"show-command-" + comando: sim for comando in comandos.split()})
    config = {}
    for numero, (tipo, opcoes) in lista.items():
        config["/plugins/plugin-%d" % numero] = tipo
        config.update({"/plugins/plugin-%d/%s" % (numero, chave): valor for chave, valor in opcoes.items()})
    return config


def itens_do_modo(modo):
    """O pouco que muda nos itens quando a barra vira a do Windows: relógio em duas linhas e menu só com o desenho."""
    windows = modo == "windows"
    return {
        "/plugins/plugin-1/show-button-title": not windows,
        "/plugins/plugin-3/digital-layout": U(1 if windows else 3),  # 1 = hora em cima da data, 3 = uma linha só
        "/plugins/plugin-3/digital-time-format": "%H:%M" if windows else "%a %d %b, %H:%M",
        "/plugins/plugin-3/digital-time-font": "Sans 9" if windows else "Sans Bold 10",
    }


def gravar_dock(nucleo, icone, de_fabrica):
    """Arquivo do docklike. Os programas que a pessoa prendeu na dock ficam como estão."""
    caminho = PAINEL + "/docklike-20.rc"
    arquivo = GLib.KeyFile()
    try:
        arquivo.load_from_file(caminho, GLib.KeyFileFlags.NONE)
    except GLib.Error:
        pass
    padrao = {"showPreviews": "true", "previewScale": "0.3", "previewSleep": "3000", "noWindowsListIfSingle": "false",
              "indicatorColorFromTheme": "false", "indicatorColor": "rgb(223,232,255)", "inactiveColor": "rgb(223,232,255)",
              "indicatorStyle": "3", "inactiveIndicatorStyle": "3",
              "pinned": "".join(programas(FIXOS_DOCK, ";"))}
    try:
        tem = set(arquivo.get_keys("user")[0])
    except GLib.Error:
        tem = set()
    for chave, valor in padrao.items():
        if chave not in tem or (de_fabrica and chave != "pinned"):
            arquivo.set_value("user", chave, valor)
    arquivo.set_value("user", "forceIconSize", "true")
    arquivo.set_value("user", "iconSize", str(icone))
    nucleo.gravar(caminho, arquivo.to_data()[0])


# ---------- escolha da pessoa ----------
def some_sozinha(dados, modo):
    """Enquanto a pessoa não escolher, a dock some quando uma janela precisa do lugar (a tela é baixa: fixa, ela corta
    a janela e sobra uma faixa vazia). A barra igual à do Windows fica sempre à vista."""
    return min(2, int(dados.get("esconder_dock") or 0)) if dados.get("escolheu_esconder") else int(MODOS[modo][2] is not None)


def escolha(dados):
    modo = dados.get("posicao") if dados.get("posicao") in MODOS else "embaixo"
    tamanho = TAMANHO_ANTIGO.get(dados.get("tamanho"), dados.get("tamanho"))
    return (modo, tamanho if tamanho in TAMANHOS else 4, some_sozinha(dados, modo),
            dados.get("estilo_barra") if dados.get("estilo_barra") in ESTILOS else "flutuando")


def avisos():
    """Os avisos e a barrinha do volume aparecem embaixo, à esquerda: é o único canto que não cobre a central, a dock nem os
    botões da janela, em nenhuma das posições. bottom-center não serve: o xfce4-notifyd 0.9 começa a desenhar no meio, e sai torto."""
    agora = ler("/", "xfce4-notifyd")
    for chave, valor in (("/notify-location", "bottom-left"), ("/gauge-ignores-dnd", True)):  # a barrinha aparece também no Modo estudo
        if chave not in agora:
            xfconf("SetProperty", "sv", chave, variante(valor), canal="xfce4-notifyd")


# ---------- desligar e ligar a barra ----------
@contextlib.contextmanager
def uma_por_vez():
    """Cor e posição mexem nos mesmos arquivos e na mesma barra: a segunda troca espera a primeira acabar."""
    pasta = os.open(PASTA, os.O_RDONLY)
    try:
        fcntl.flock(pasta, fcntl.LOCK_EX)
        yield
    finally:
        os.close(pasta)


def ligada():
    return dbus("org.freedesktop.DBus", "/org/freedesktop/DBus", "NameHasOwner", GLib.Variant("(s)", ("org.xfce.Panel",)))[0]


def espera(condicao, segundos):
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:
        if condicao():
            return True
        time.sleep(0.05)
    return False


def parar():
    """Fecha a barra e devolve as variáveis com que ela rodava, para a próxima nascer igual.

    Não usar Terminate(true), "xfce4-panel -r" nem "--quit": no primeiro, a barra nova às vezes nasce antes
    de a velha sair, acha que já existe uma e desiste (3 vezes em 30 no teste); os outros abrem janela de erro."""
    ambiente = {chave: valor for chave, valor in os.environ.items() if chave != "LC_ALL"}
    pid = 0
    try:
        pid = dbus("org.freedesktop.DBus", "/org/freedesktop/DBus", "GetConnectionUnixProcessID",
                   GLib.Variant("(s)", ("org.xfce.Panel",)))[0]
        with open("/proc/%d/environ" % pid) as arq:
            ambiente = dict(par.split("=", 1) for par in arq.read().split("\0") if "=" in par)
        dbus("org.xfce.Panel", "/org/xfce/Panel", "Terminate", GLib.Variant("(b)", (False,)))
    except (GLib.Error, OSError):  # não estava ligada
        pass
    if not espera(lambda: not ligada(), 10) and pid:  # travou e não sai por bem
        os.kill(pid, signal.SIGKILL)
        espera(lambda: not ligada(), 3)
    return ambiente


def ligar(ambiente):
    for _ in range(3):
        subprocess.Popen(["xfce4-panel"], env=ambiente, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if espera(ligada, 10):
            return True
    return False


def religar():
    return ligar(parar())


# ---------- fazer a troca ----------
def trocar(nucleo, quer, de_fabrica=False):
    """Prepara tudo com a barra ligada. Ela só some no instante de gravar, e sempre volta.
    de_fabrica: refaz também as opções dos itens, menos os programas que a pessoa prendeu."""
    dados = nucleo.ler_ajustes()
    modo, tamanho, esconder, estilo = escolha(quer)
    primeira = de_fabrica and "posicao" not in dados  # primeira montagem: a barra que existia sai inteira
    nucleo.gravar(PASTA + "/dock.css", folha(modo, estilo))
    tela = nucleo.tamanho_da_tela()
    nucleo.aplicar_cor(dados["cor"], dados.get("claro", False), primeira, *tela)

    # itens e painéis que a pessoa tiver colocado por conta própria continuam
    antes, existem = ({}, {}) if primeira else (ler("/panels"), ler("/plugins"))
    atuais = antes.get("/panels")
    atuais = atuais if isinstance(atuais, list) else []
    usados = [i for n in atuais if n in (1, 3, 4) for i in antes.get("/panels/panel-%d/plugin-ids" % n, [])]
    extras = [i for i in dict.fromkeys(usados) if i not in DO_KIT and "/plugins/plugin-%d" % i in existem]
    tom = nucleo.paleta(dados["cor"])["barra"]
    cor = [int(tom[i:i + 2], 16) / 255 for i in (1, 3, 5)] + [0.0 if nucleo.barra_sem_fundo({"posicao": modo, "estilo_barra": estilo}) else 1.0]
    ordem, icone, config = paineis(modo, tamanho, esconder, cor, extras, tela[1])
    ordem += [n for n in atuais if n not in (1, 2, 3, 4)]
    novos = itens()
    # número do kit ocupado por outro tipo de item (configuração perdida numa queda de luz): refaz o item inteiro
    perdidos = tuple(chave for chave, tipo in novos.items() if chave.count("/") == 2 and existem.get(chave, tipo) != tipo)
    for chave, valor in novos.items():
        if chave not in existem or chave.startswith(perdidos) or (de_fabrica and not chave.endswith("/favorites")):
            config[chave] = valor
    config.update(itens_do_modo(modo))
    config.update({"/configver": 2, "/panels": ordem, "/panels/dark-mode": True})
    with contextlib.suppress(GLib.Error):
        avisos()

    for sinal in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):  # fechar o terminal agora deixaria a barra pela metade
        signal.signal(sinal, lambda *_: None)
    ambiente = parar()
    try:
        for raiz in ("/panels", "/plugins") if primeira else ():
            with contextlib.suppress(GLib.Error):
                xfconf("ResetProperty", "sb", raiz, True)
        for chave, valor in config.items():
            xfconf("SetProperty", "sv", chave, variante(valor))
        gravar_dock(nucleo, icone, de_fabrica)
        os.makedirs(PAINEL + "/launcher-7", exist_ok=True)
        if os.path.isfile(APPS + "/" + CENTRAL):
            shutil.copy(APPS + "/" + CENTRAL, PAINEL + "/launcher-7/")
        dados = nucleo.ler_ajustes()
        dados.update(posicao=modo, tamanho=tamanho, esconder_dock=esconder, estilo_barra=estilo)
        if quer.get("escolheu_esconder"):
            dados["escolheu_esconder"] = True
        nucleo.gravar(nucleo.AJUSTES, json.dumps(dados))
    finally:
        ligou = ligar(ambiente)
    return ligou


# ---------- linha de comando ----------
def carregar_nucleo():
    """As funções de cor e de gravação moram na central; não vale repetir aqui."""
    caminho = os.path.join(os.path.dirname(os.path.abspath(__file__)), "central-rapida.py")
    guia = importlib.util.spec_from_file_location("nucleo", caminho)
    nucleo = importlib.util.module_from_spec(guia)
    guia.loader.exec_module(nucleo)
    return nucleo


def principal():
    args = argparse.ArgumentParser(description="Posição e tamanho da barra e da dock")
    acao = args.add_mutually_exclusive_group(required=True)
    acao.add_argument("--aplicar", choices=MODOS, metavar="MODO", help=", ".join(MODOS))
    acao.add_argument("--montar", action="store_true", help="refaz tudo de fábrica na posição já escolhida")
    acao.add_argument("--atualizar", action="store_true", help="só acrescenta o que falta")
    args.add_argument("--tamanho", type=int, choices=TAMANHOS)
    args.add_argument("--esconder", choices=ESCONDER)
    args.add_argument("--barra", choices=ESTILOS)
    pedido = args.parse_args()
    nucleo = carregar_nucleo()
    with uma_por_vez():
        quer = nucleo.ler_ajustes()
        for nome, valor in (("posicao", pedido.aplicar), ("tamanho", pedido.tamanho), ("estilo_barra", pedido.barra)):
            if valor:
                quer[nome] = valor
        if pedido.esconder:
            quer.update(escolheu_esconder=True, esconder_dock=ESCONDER[pedido.esconder])
        return 0 if trocar(nucleo, quer, pedido.montar) else 1


if __name__ == "__main__":
    sys.exit(principal())
